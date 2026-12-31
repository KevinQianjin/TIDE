"""Replay ledger checks for v6. Reuse the unmodified v5 grading checks."""

from collections import Counter
from pathlib import Path
import gzip
import json
import sys

import numpy as np
from receipts import require, digest, canonical
from city_map import arrays
from blind_judge import score
from model_field import FIELD
from hydraulic_rank import WIDTH
from six_field import ACTIVE

sys.path.insert(0, str(Path(__file__).resolve().parent))
import six_bench as studies  # noqa: E402
import six_protocol as protocol  # noqa: E402
import verify_selection as v5  # noqa: E402

SHARED = "channels cost confidence detected exact false hits mae matched maxVisits metres mobile readings recovered status steps visits".split()


def restore_v5_shape(row, arm, network, meters, live):
    rec = row["arms"][arm]
    pred = rec["decision"]
    sel = pred["selection"]
    path = rec["plan"]
    checks = [i for i in path if i >= 0]
    mobile = [i for i in checks if not live[i]]
    require(mobile == rec["mobilePlan"] and len(mobile) == sel["extra"])
    require(
        sel["available"] == row["responders"]
        and sel["stations"] == meters
        and sel["links"] == network
    )
    require(sel["limit"] == 24 and sel["groups"] == sum(sel["experts"].values()))
    require(
        rec["lock"] == digest(canonical(dict(decision=pred, limitations=rec["reasons"]))),
        "Edited pre-grade result",
    )
    require(pred["actions"] == len(path) and pred["batches"] == len(rec["remote"]))
    require(pred["isolation"] == {}, "Numeric studies must not claim OS isolation")
    require(
        [x["i"] for x in pred["sites"]] == rec["detected"] and pred["readings"] == rec["readings"]
    )
    for key in ("visits", "status", "cost", "seconds", "confidence", "omitted", "unknown"):
        require(pred[key] == rec[key])
    if rec["status"] in ("located", "clear"):
        require(rec["confidence"] >= 0.95 and rec["omitted"] <= 0.005 and len(set(checks)) >= 2)
        require(not rec["detected"] or set(checks) - set(rec["detected"]))
        require(not rec["reasons"])
    else:
        require(rec["reasons"])
    if not row["pct"]:
        require(not rec["detected"] and not path and rec["reasons"] == [{"kind": "no-data"}])
    if 0 < row["pct"] < 100:
        require("coverage" in [r["kind"] for r in rec["reasons"]])
    require([i for i, z in rec["signal"]] == rec["detected"])
    counts = Counter(checks)
    for v in pred["sites"]:
        require(v["visits"] == counts[v["i"]] and len(v["point"]) == 2)
        require(np.isfinite(v["point"]).all() and 0 <= v["level"] <= 100)
    codes = rec["clocks"]
    require(len(codes) == len(checks) and set(codes) <= {0, 4} and codes.count(4) == rec["timed"])
    require("timed" not in sel or sel["timed"] == rec["timed"])
    if arm in ("v5", "v6fixed"):
        require(not any(codes))
    if arm != "v5":
        require(sel["generation"] == 6 and sel["extraTime"] == 0 and sel["extraCost"] == 0)
        require(all(0.999 <= q["p"] <= 1 for q in pred["sites"]))
        require(all(z >= 4.75 for _, z in rec["signal"]))
        require(sel["confirmed"] == len(pred["sites"]))
        if sel["belief"] is not None:
            est = sel["belief"]
            require(0 <= est["low"] <= est["high"] <= network and 0 <= est["excluded"] <= 0.005)
            require(
                est["scope"] == ("responding-plus-confirmed" if row["pct"] < 100 else "responding")
            )
    # The newer acquisition is permitted to change the stimulus, never
    # the number of channels, number of epochs, unit price or visit limit.
    expect_active = 0 < row["pct"] < 100 and arm in ("v6", "pulseFrozen")
    require(path.count(ACTIVE) == int(expect_active))
    require(path.count(FIELD) + path.count(ACTIVE) <= 1)
    if expect_active:
        require(sel["channel"] == "pulse" and sel["graphUsed"] and sel["telemetry"] > 0)
        require(len(set(mobile)) <= sel["newLimit"] == 24)
        require(all(t == 4 for i, t in zip(checks, codes, strict=True) if not live[i]))

    def oldtag(site):
        return FIELD if site == ACTIVE else site

    ledger = []
    reads = (10 if row["mode"] == "drain" else 7) * len(checks)
    for (site, k, nr), width in zip(rec["remote"], rec["shape"], strict=True):
        require(0 < nr <= width)
        if site in (ACTIVE, FIELD):
            require(width == k * WIDTH and nr == 3 * k + 2 * sel["epochs"])
        if site in (-2, -3):
            require(nr == width == k * 3)
        if site == -1:
            require(nr == width - (k + 1 if k < meters else 0))
        ledger.append([oldtag(site), width, k])
        reads += nr
    require(reads == rec["readings"])
    mobile_hits = [(i, t) for t, i in rec["foundAt"]]
    require(len(set(i for i, t in mobile_hits)) == len(mobile_hits))
    converted = dict(
        rec,
        planned=[oldtag(i) for i in path],
        fieldVisits=mobile,
        checked=sel.get("checked", 0),
        fixedAt=sorted(mobile_hits),
        trials=sel.get("repeatBatches", 0),
        repeats=sel.get("repeatStations", 0),
        groups=sel["experts"],
        assigned=sel["assignment"],
        time=rec["seconds"],
        masked=rec["unknown"],
        distinct=sel["epochs"],
        hydraulic=sel["telemetry"],
        channelLedger=ledger,
    )
    # No relaxed verifier fork. Normalize the remote operation ID only,
    # after validating actual operation, shape and distinct sample count.
    v5.validate_trial(dict(row, arms={arm: converted}), arm, network, meters)
    return converted


def compare_old(row, control, source):
    require(
        all(
            row[key] == source[key]
            for key in (
                "identity",
                "mode",
                "j",
                "pattern",
                "pct",
                "noise",
                "responders",
                "response",
                "missing",
                "truth",
                "levels",
                "suite",
            )
        )
    )
    base = source["arms"]["auto"]
    for key in SHARED + [
        "channelLedger",
        "fieldVisits",
        "planned",
        "masked",
        "time",
        "distinct",
        "hydraulic",
        "checked",
        "repeats",
        "trials",
        "groups",
        "assigned",
    ]:
        require(control[key] == base[key], "Original strategy differs at " + key)
    for key, value in source["survey"].items():
        require(row["survey"][key] == value, "Different v5 observations")


def rows(folder, suite):
    with gzip.open(folder / (suite + ".jsonl.gz"), "rb") as f:
        for line in f:
            yield json.loads(line)


def validate(suite, spec=None, dev=None):
    base = dev or protocol.OUT
    detail = json.loads((base / (suite + ".json")).read_bytes())
    raw = gzip.decompress((base / (suite + ".jsonl.gz")).read_bytes())
    require(
        detail["source"] == "synthetic"
        and digest(raw) == detail["sha256"]
        and detail["suite"] == suite
    )
    records = [json.loads(t) for t in raw.splitlines()]
    del raw
    test = spec["tests"][suite] if spec else detail
    if spec:
        require(detail["code"] == spec["code"] and detail["sources"] == spec["sources"])
        require(all(test[k] == detail[k] for k in ("repeat", "arms", "seed")))
    require((dev or spec) and detail["arms"] == list(studies.ARMS[suite]))
    jobs = {digest(canonical(r)): r for r in studies.jobs(suite, test["seed"], test["repeat"])}
    require(len(jobs) == detail["cases"] == len(records))
    old = {}
    if suite in protocol.COMMITTED and spec:
        old = {r["identity"]: r for r in rows(protocol.BASE, protocol.COMMITTED[suite])}
        require(jobs.keys() == old.keys())
    for row in records:
        key = row["identity"]
        case = jobs.pop(key)
        mode = row["mode"]
        require(all(row[k] == case[k] for k in ("j", "mode", "pattern", "pct", "noise", "suite")))
        n, k = len(arrays(mode)["a"]), len(arrays(mode + "_survey")["pairs"])
        sites = case["world"]["sites"]
        require(row["truth"] == [q[0] for q in sites] and row["levels"] == [q[1] for q in sites])
        require(row["responders"] == (k * case["pct"] + 50) // 100)
        live = v5.responding(case, row["responders"])
        require(
            row["response"] == int(live.sum())
            and row["missing"] == [i for i in row["truth"] if not live[i]]
        )
        for sha in row["survey"].values():
            v5.hexd(sha)
        require(set(row["arms"]) == set(detail["arms"]))
        control = None
        for arm in detail["arms"]:
            a = restore_v5_shape(row, arm, n, k, live)
            grade = score(mode, a["decision"], case["world"])
            require(all(grade[j] == a[j] for j in ("exact", "matched", "hits", "false")))
            require(grade["severityMAE"] == a["mae"] and grade["distanceMAE"] == a["metres"])
            if control is None:
                control = a
                if old:
                    compare_old(row, control, old.pop(key))
            require(
                control["remote"] == [[FIELD if i == ACTIVE else i, w, r] for i, w, r in a["remote"]]
            )
            require(control["channelLedger"] == a["channelLedger"])
    require(not old and not jobs and studies.summarize(records) == detail["metrics"])
    print(
        suite,
        len(records),
        "world conditions",
        len(detail["arms"]) * len(records),
        "policy runs fully graded",
        flush=True,
    )
    return records
