"""Reconstruct the local study design, grades, accounting and paired comparisons.

This checks the published evidence. Run selection_bench.py for a new numeric
replay, challenge_check.py for a fresh OS isolation exercise and blind_verify
with the separate judge receipt for a specific privately retained opening.
"""

from collections import Counter
import gzip
import hashlib
import json
import sys
import math

import numpy as np
from common import ROOT
from chamber import manifest, fingerprint
from city_map import arrays
from receipts import digest, require, canonical, hexd
from model_field import FIELD, MAX_FIELD, VERSION
from selection import MOBILE_LIMIT, NAMES
from expert_policy import parameters
from hydraulic_rank import WIDTH

sys.path.insert(0, str(ROOT / "tools"))
import selection_bench as bench  # noqa: E402
import selection_stats as stats  # noqa: E402
import selection_table  # noqa: E402
import audit_stops  # noqa: E402
import offline_audit  # noqa: E402
import priority_examples  # noqa: E402
import model_examples  # noqa: E402
from fit_policy import dependencies, FIT, RETENTION  # noqa: E402

REPEATS = {"network": 24, "stress": 64, "layout": 16, "capacity": 8}
OUT = ROOT / "reports/selection"


def read(stem):
    return json.loads((OUT / (stem + ".json")).read_bytes())


def hashes(pairs):
    for filename, expected in pairs.items():
        f = ROOT / filename
        require(
            f.resolve().is_relative_to(ROOT)
            and not f.is_symlink()
            and f.is_file()
            and digest(f.read_bytes()) == expected,
            "Evidence mismatch " + filename,
        )


def weights(mode):
    a, b, c = (read(mode + "-" + kind) for kind in ("training", "priority", "policy"))
    for key, row in zip(("selection", "priority", "policy"), (a, b, c), strict=True):
        require(row["mode"] == mode)
        file = "data/adaptive/" + mode + "-" + key + ".npz"
        hashes({file: row["weights"]})
        with np.load(ROOT / file, allow_pickle=False) as z:
            require(all(np.isfinite(v).all() for v in z.values()), "Non-finite weights")
            if key == "selection":
                require(sum(v.size for v in z.values()) == a["parameters"] == 8089)
            if key == "priority":
                require(
                    sum(z[k].size for k in z if k not in ("center", "scale"))
                    == b["parameters"]
                    == 5043
                )
    hashes(a["inputs"]["inputs"])
    hashes(a["code"])
    hashes(b["code"])
    hashes({"data/adaptive/" + mode + "-gnn.npz": a["baseWeights"]})
    require(
        canonical(a["inputs"]["splits"]) == canonical(model_examples.SPLIT)
        and a["train"] == 384
        and a["validation"] == 96
        and a["trainingLabels"] > 18000
    )
    require(a["n"] == len(arrays(mode)["a"]) and a["width"] == 44 and a["layers"] == 3)
    require(a["epochs"] == len(a["history"]) >= 32 and 0 < a["best"] <= a["epochs"])
    selected = a["history"][a["best"] - 1]
    require(
        selected["epoch"] == a["best"]
        and selected["targets"] == a["baseline"]["targets"]
        and selected["recall24"] > a["baseline"]["recall24"]
    )
    require(0 <= a["parity"] < 0.0005 and 0 <= b["parity"] < 0.0005, "CUDA and portable parity")
    require(
        b["inputs"]["dependencies"] == priority_examples.sources(mode)
        and canonical(b["inputs"]["splits"]) == canonical(priority_examples.SPLITS)
    )
    require(
        len(b["history"]) == 3
        and b["epochs"] >= 36
        and all(any(x["epoch"] == s["best"] for x in s["history"]) for s in b["history"])
    )
    for stage in ("training", "validation"):
        require(0 < b[stage + "Exposed"] <= min(b[stage + "Candidates"], b[stage + "Targets"]))
    for grade in b["validation"].values():
        require(
            grade["exposed"] == b["validationExposed"]
            and 0 <= grade["top1"] <= grade["top6"] <= grade["top24"] <= grade["exposed"]
            and 0 <= grade["ap"] <= 1
        )
    require(
        c["sources"] == dependencies(mode)
        and c["split"] == list(priority_examples.SPLITS["calibration"])
        and c["fit"] == FIT
        and c["retention"] == RETENTION
        and len(c["frontier"]) == MOBILE_LIMIT
        and c["mean"]
        == next(q["mean"] for q in c["frontier"] if q["retained"] >= q["goal"] * RETENTION)
        and c["localCap"] == MOBILE_LIMIT
    )
    w, cuts = parameters(mode)
    require(len(w) == c["coefficients"] and c["deviance"][-1] < c["deviance"][0])
    for j, name in enumerate(bench.ARMS[1:]):
        require(cuts[j] == c["thresholds"][name])
        for phase, n in (("calibration", FIT), ("validation", c["split"][1] - FIT)):
            r = c[phase][name]
            require(
                r["episodes"] == n
                and r["mean"] == r["proposals"] / n
                and r["maxVisits"] <= MOBILE_LIMIT
            )
            require(
                0 <= r["retained"] <= min(r["exposed"], r["proposals"]) and r["exposed"] <= r["truth"]
            )
            if phase == "calibration":
                require(r["mean"] <= c["mean"])


def field():
    r = read("transfer")
    hashes(r["files"])
    with np.load(ROOT / "data/adaptive/drain-transfer.npz", allow_pickle=False) as z:
        idx, p, x = z["idx"], z["ptr"], z["values"]
        require(float(z["anchor"]) == r["anchor"] and float(z["cutoff"]) == r["cutoff"])
        require(
            len(p) == 135249
            and p[0] == 0
            and np.min(np.diff(p)) >= 0
            and p[-1] == len(idx) == r["pairs"]
        )
        require(
            x.shape == (len(idx), 3, 2)
            and np.isfinite(x).all()
            and idx.min() >= 0
            and idx.max() < len(p) - 1
            and len(np.unique(idx)) == r["sources"]
            and (np.diff(p) > 0).sum() == r["sensors"]
        )
        require(
            np.all(np.repeat(np.arange(len(p) - 1), np.diff(p)) != idx),
            "Self response in transfer bank",
        )
        require(r["checked"]["sources"] >= 96 and r["checked"]["maxRelative"] < 0.001)
    parity = read("field-parity")
    hashes(parity["sources"])
    q = parity["rows"]
    require(len(q) == 28 and sum(x["n"] for x in q) == 4340688)
    require({x["source"] for x in q} == {None, "archive", "archive3", "archive4", "gauge"})
    for mode in bench.NETWORKS:
        require({r["noise"] for r in q if r["mode"] == mode} == set(bench.NOISE))
        for r in q:
            hexd(r["hash"])
            require(0 < r["n"] <= MAX_FIELD * WIDTH and r["n"] % WIDTH == 0)


def responding(job, count):
    """Independently recover the returned links from the public study seed.

    Rebuild the two allocation procedures without constructing a plant.
    Thresholding the order statistic instead of sorting every station is
    enough for membership. Resolve exact ties in original station order.
    """
    data = arrays(job["mode"] + "_survey")
    pairs = data["pairs"]
    n = len(data["mid"])
    if count == len(pairs):
        return np.ones(n, bool)
    live = np.zeros(n, bool)
    if not count:
        return live
    salt = job["salt"]
    if job["pattern"] == "cluster":
        rng = np.random.default_rng([int(salt[:14], 16), 89])
        axis = rng.normal(size=2)
        projection = data["mid"][pairs[:, 0]] @ axis
        projection += rng.normal(0, 150, len(pairs)) * np.linalg.norm(axis)
        keys = projection
    else:
        require(job["pattern"] == "scattered")
        raw = hashlib.shake_256(("TIDE4/stations/" + salt).encode("ascii"))
        keys = np.frombuffer(raw.digest(4 * len(pairs)), dtype="<u4")
    cut = np.partition(keys, count - 1)[count - 1]
    keep = keys < cut
    keep[np.flatnonzero(keys == cut)[: count - int(keep.sum())]] = True
    links = pairs[keep].ravel()
    live[links[links >= 0]] = True
    return live


def check_coverage(row, job):
    live = responding(job, row["responders"])
    require(
        live.sum() == row["response"] and [i for i in row["truth"] if not live[i]] == row["missing"],
        "Returned links disagree with the precommitted placement",
    )
    for trial in row["arms"].values():
        require(
            [i for i in trial["planned"] if i >= 0 and not live[i]] == trial["fieldVisits"],
            "Offline checks do not match paid direct visits",
        )
    return live


def validate_trial(r, arm, n, k):
    a = r["arms"][arm]
    truth = set(r["truth"])
    silent = set(r["missing"])
    got = set(a["detected"])
    path = a["planned"]
    local = [i for i in path if i >= 0]
    count = Counter(local)
    require(max(local, default=0) < n and len(path) == a["steps"] <= bench.LIMIT)
    require(len(local) == a["visits"] and max(count.values(), default=0) == a["maxVisits"] <= 3)
    require(got <= set(local) and len(got) == len(a["detected"]), "Unconfirmed positive")
    mobile = a["fieldVisits"]
    require(
        len(mobile) == a["mobile"] <= MOBILE_LIMIT
        and mobile == [i for i in local if i in set(mobile)]
    )
    require(set(mobile) & truth == set(local) & silent and a["checked"] == len(set(mobile)))
    require(
        a["recovered"] == len(got & silent)
        and a["hits"] == len(got & truth)
        and a["false"] == len(got - truth)
    )
    require(
        {i for i, _ in a["fixedAt"]} == got & set(mobile)
        and len(a["fixedAt"]) == len(got & set(mobile))
    )
    for i, t in a["fixedAt"]:
        require(0 < t <= len(mobile) and mobile[t - 1] == i)
    require(a["matched"] == (truth == got))
    require(
        a["exact"]
        == (a["matched"] and a["status"] == ("located" if truth else "clear") and a["readings"] > 0)
    )
    require(
        a["masked"] == n - r["response"]
        and 0 <= a["trials"] <= 2
        and a["repeats"] <= 64 * a["trials"]
    )
    require(
        all(
            (a[key] is None if not a["hits"] else math.isfinite(a[key]) and a[key] >= 0)
            for key in ("mae", "metres")
        )
    )
    if r["pct"] < 100:
        require(
            not a["exact"] and a["confidence"] is None and a["status"] in ("uncertain", "partial")
        )
    if not r["pct"]:
        require(not path and not got and not a["readings"])
    if arm == "paired":
        require(FIELD not in path and not mobile and not a["assigned"] and not a["groups"])
    else:
        require(
            set(a["groups"]) == set(NAMES)
            and sum(a["groups"].values()) == {"supply": 3271, "drain": 20527}[r["mode"]]
        )
        hexd(a["assigned"])
    ledger = a["channelLedger"]
    require([q[0] for q in ledger] == [i for i in path if i < 0])
    require(path.count(FIELD) <= 1 and path.count(-1) == int(r["pct"] > 0))
    require(sum(w for _, _, w in ledger) == a["channels"])
    require(sum(w for i, _, w in ledger if i == FIELD) == a["hydraulic"] <= MAX_FIELD)
    reads = (10 if r["mode"] == "drain" else 7) * len(local)
    for i, width, w in ledger:
        require(0 < w and i in (-1, -2, -3, FIELD))
        if i == FIELD:
            require(w <= a["distinct"] <= 3 * w and width == w * WIDTH)
            reads += 2 * a["distinct"] + 3 * w
        elif i == -1:
            require(w == r["responders"])
            d = (6 * w if r["mode"] == "drain" else 3) + 3 * w
            require(width == d + (w + 1 if w < k else 0))
            reads += d
        else:
            require(width == 3 * w and w <= r["responders"])
            reads += width
    require(
        a["readings"] == reads
        and a["cost"] == round(bench.COST_STATION * a["channels"] + bench.VISIT * len(local), 2)
    )
    require(a["time"] == 10 * len(ledger) + 350 * path.count(FIELD) + 12 * len(local))


def ledger(suite, protocol, coverage=None):
    d = read(suite)
    require(
        suite == d["suite"]
        and d["quick"] is False
        and d["version"] == 3
        and d["seed"] == protocol["seeds"][suite]
    )
    require(
        d["limit"] == bench.LIMIT == 204
        and d["visitsPerSite"] == 3
        and d["mobile"] == MOBILE_LIMIT == 24
        and d["fieldCap"] == MAX_FIELD == 16384
        and d["stationPrice"] == 3.6
        and d["visitPrice"] == 4.6
    )
    require(
        d["code"] == protocol["code"] == fingerprint(selection=True)
        and d["sources"] == protocol["sources"] == bench.sources()
    )
    require(
        d["arms"] == protocol["arms"][suite] == list(bench.strategies(suite))
        and d["repeats"] == REPEATS[suite]
    )
    content = gzip.decompress((OUT / (suite + ".jsonl.gz")).read_bytes())
    require(digest(content) == d["sha256"])
    rows = [json.loads(line) for line in content.splitlines()]
    require(sorted({r["pct"] for r in rows}) == d["grid"])
    jobs = bench.trials(d["seed"], d["repeats"], False, suite)
    cases = {digest(canonical(t)): t for t in jobs}
    require(len(rows) == len(cases) == len(jobs) == d["cases"])
    for r in rows:
        job = cases.pop(r["identity"])
        require(all(r[k] == job[k] for k in ("mode", "j", "pct", "noise", "pattern", "suite")))
        mode = r["mode"]
        n, k = len(arrays(mode)["a"]), len(arrays(mode + "_survey")["pairs"])
        target = job["world"]["sites"]
        require(r["truth"] == [s[0] for s in target] and r["levels"] == [s[1] for s in target])
        require(set(r["missing"]) <= set(r["truth"]) and len(set(r["missing"])) == len(r["missing"]))
        require(
            r["responders"] == (r["pct"] * k + 50) // 100
            and 0 <= 2 * r["responders"] - r["response"] <= 1
        )
        if not r["pct"] or r["pct"] == 100:
            require(r["missing"] == (r["truth"] if not r["pct"] else []))
        require(set(r["arms"]) == set(d["arms"]))
        live = check_coverage(r, job)
        if coverage is not None:
            coverage.add(r, live)
        for key in r["survey"].values():
            hexd(key)
        same = r["arms"]["auto"]["channelLedger"]
        for arm in d["arms"]:
            validate_trial(r, arm, n, k)
            if arm != "paired":
                require(
                    r["arms"][arm]["channelLedger"] == same,
                    "Different remote channels or instrument widths",
                )
    require(not cases and bench.aggregate(rows) == d["metrics"], "Recomputed grades")
    print(suite, len(rows), "matched trials", len(rows) * len(d["arms"]), "runs", flush=True)
    return rows


def openings():
    expected = set(
        """public-network commitment locked-diagnosis explanation measurement request decision event-order
        judge-ack display-event frame-hash forecast minute opened-answer grade sealed-noise noise-grade
        receipt-identity receipt-seal receipt-lock receipt-forecast model-policy expert-map model-steps receipt-model
        hydraulic-channel hydraulic-epoch""".split()
    )
    integ = read("openings")
    hashes(integ["sources"])
    require(integ["observer"] == fingerprint(selection=True))
    require(len(integ["cases"]) == 2 and {q["mode"] for q in integ["cases"]} == set(bench.NETWORKS))
    for r in integ["cases"]:
        require(
            len(r["rejected"]) == len(expected) == 27
            and set(r["rejected"]) == expected
            and r["replay"]
            and r["removed"]
            and r["archive"]
            and r["unchanged"]
            and r["privateReceipt"]
        )
        require(r["measurements"] > r["telemetry"] > 0 and r["forecast"] == "ready")


def challenges():
    code = fingerprint(selection=True)
    table = read("challenge")["cases"]
    variants = {
        "normal",
        "off",
        "swap",
        "stable",
        "change",
        "pauseOff",
        "clear",
        "physical",
        "online0",
        "online1",
        "online37",
        "online99",
        "weather",
        "noise150",
        "noise200",
        "mixed",
    }
    require(
        len(table) == 32
        and {(r["mode"], r["variant"]) for r in table}
        == {(mode, v) for mode in ("supply", "drain") for v in variants},
        "Challenge coverage",
    )
    for r in table:
        p = r["proof"]
        require(
            p["appContainer"]
            and p["capabilities"] == 0
            and p["jobLimit"] == 1
            and p["code"] == code
            and p["files"] == len(manifest(selection=True))
            and p["profileRemoved"]
            and p["outsideDenied"]
            and p["writeDenied"]
            and p["networkDenied"],
            "Worker guard evidence",
        )
        a = r["audit"]
        require(
            r["replay"]
            and a["reproduced"]
            and a["values"] == a["matching"] == r["readings"]
            and not a["different"]
            and not a["maxIntegerDelta"],
            "Meter reproduction",
        )
        require(
            r["preReveal"] and r["forecast"] == ("ready" if r["readings"] else "no-data"),
            "Forecast sequence",
        )
        require(
            r["hits"] + r["miss"] == r["n"]
            and r["exact"]
            == (
                r["status"] in ("clear", "located")
                and r["readings"] > 0
                and not r["miss"]
                and not r["false"]
            ),
            "Strict set grade",
        )
        v = r["variant"]
        pct = int(v[6:]) if v.startswith("online") else 37 if v == "mixed" else 100
        noise = int(v[5:]) if v.startswith("noise") else 150 if v == "mixed" else 100
        require(r["coverage"] == pct and r["noise"] == noise, "Sealed settings")
        require(r["pinPolicy"] == "network-v1", "Pins must use indexed links")
        why = r["limitations"]
        require(
            bool(why) == (r["status"] in ("partial", "uncertain")),
            "Explanation on inconclusive runs",
        )
        if 0 < pct < 100:
            require("coverage" in why, "Coverage reason")
        if v in ("off", "online0", "pauseOff"):
            require(why == (["interrupted"] if v == "pauseOff" else ["no-data"]), "Interrupted feed")
        require(r["matched"] == (not r["miss"] and not r["false"]), "Match display vs grade")
        if pct < 100:
            require(
                0 <= r["offlineMisses"] <= r["miss"]
                and not r["exact"]
                and r["stations"] == (pct * r["network"] + 50) // 100,
                "Missing station accounting",
            )
        if v in ("off", "online0"):
            require(
                r["readings"] == r["visits"] == r["hits"] == 0 and r["status"] == "uncertain",
                "No feed",
            )
        if v.startswith("online"):
            require(
                r["stations"] == (int(v[6:]) * r["network"] + 50) // 100 and not r["exact"],
                "Partial feed",
            )
        if v in ("stable", "change"):
            require(r["stability"]["detected"] == (v == "change"), "Second measurement")
        if v == "swap":
            require(r["matchSource"] and not r["exact"], "Source vs sealed answer")

        require(r["policy"] == VERSION and "testRun" not in r)
        s = r["selection"]
        if v in ("stable", "change"):
            require(s is None)
            continue
        require(s and sum(s["experts"].values()) == s["groups"] and set(s["experts"]) == set(NAMES))
        require(0 <= s["extra"] <= MOBILE_LIMIT and s["extra"] <= r["visits"])
        hexd(s["assignment"])
        if 0 < pct < 100:
            require(0 < s["telemetry"] <= MAX_FIELD and s["noise"] > 0 and s["graphUsed"])


def verify():
    if not __debug__:
        raise ValueError("Run without optimisation")
    field()
    for mode in bench.NETWORKS:
        weights(mode)
    print(
        "Selection weights, training inputs, cross-link responses and browser parity verified",
        flush=True,
    )
    challenges()
    openings()
    protocol = read("protocol")
    require(
        protocol["version"] == 3
        and protocol["stats"] == digest((ROOT / "tools/selection_stats.py").read_bytes()),
        "Unregistered analysis",
    )
    seeds = set(protocol["seeds"].values())
    reserved = (
        {bench.DEVELOPMENT}
        | {v[0] for v in model_examples.SPLIT.values()}
        | {v[0] for v in priority_examples.SPLITS.values()}
    )
    require(len(seeds) == len(REPEATS) and not seeds & reserved and protocol["repeats"] == REPEATS)
    audit = offline_audit.Coverage()
    allrows = [ledger(suite, protocol, audit) for suite in ("network", "stress", "layout")]
    audit.check()
    heavy = ledger("capacity", protocol)
    require(all(len(r["truth"]) == 96 for r in heavy))
    selection_table.check(allrows[0])
    audit_stops.check(allrows[1])
    require(stats.summary(*allrows) == read("statistics"), "Matched intervals")
    print(
        "Independent selection scores, 32 isolated exercises and 54 rejection tests verified",
        flush=True,
    )


if __name__ == "__main__":
    verify()
