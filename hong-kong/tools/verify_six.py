"""Verify the local v6 release against the frozen controls and raw study data.

No training package, network, GPU or private judge key is needed. Heavy
reconstruction is separate from fast checks of fixed calibration records.
"""

from pathlib import Path
import json
import sys
import zipfile
import numpy as np
from common import ROOT
import chamber
from receipts import digest, require, hexd
from six_field import VERSION
from six_rank import weights, RANKERS, layers
from six_priority import schedule
from selection import MOBILE_LIMIT

sys.path.insert(0, str(ROOT / "tools"))
import six_dispatch
import six_custody
import six_challenge
import six_stats
import six_protocol
from six_examples import SPLITS, sources
from six_bench import BUDGETS, bench

BASE = ROOT / "reports/autonomy"
MODES = set(bench.NETWORKS)


def read(name):
    return json.loads((BASE / (name + ".json")).read_bytes())


def hashed(file):
    p = ROOT / file
    require(p.resolve().is_relative_to(ROOT) and not p.is_symlink())
    return digest(p.read_bytes())


def check_sources(mapping):
    require(mapping and all(hashed(p) == h for p, h in mapping.items()), "Evidence source changed")


def historical():
    from v5_reference import PACK, FILE, checked

    with zipfile.ZipFile(PACK) as z:
        rows = checked(z.read(FILE))
        for f, h in rows.items():
            if (
                f.startswith("tests/")
                or f.startswith(("reports/selection/", "reports/adaptive/", "reports/city/"))
                or f
                in (
                    "tools/verify_selection.py",
                    "tools/selection_bench.py",
                    "tools/selection_stats.py",
                    "app/observer.py",
                    "app/precision_gate.py",
                    "app/autonomous.py",
                    "app/protocol.py",
                    "app/challenge_sensor.py",
                )
            ):
                require(hashed(f) == h, "Prior test or controller changed " + f)
    print("Original tests, control algorithms and historical records pinned.", flush=True)


def training():
    for mode in sorted(MODES):
        t = read(mode + "-training")
        require(t["mode"] == mode and t["epochs"] == len(t["history"]) >= 36)
        require(t["parameters"] == sum((width + 1) * k for width, k in layers().values()))
        require(t["controls"] == list(RANKERS) and t["budgets"] == list(BUDGETS))
        require(
            1 <= t["best"] <= t["epochs"]
            and [q["epoch"] for q in t["history"]] == list(range(1, t["epochs"] + 1))
        )
        require(t["portability"]["maxLogit"] < 0.001 and t["portability"]["maxGates"] < 0.0001)
        require(0 <= t["nominalBrier"] <= 1 and np.isclose(sum(t["gates"]), 1, atol=3e-5))
        check_sources(t["software"])
        w = weights(mode)
        require(t["sha256"] == hashed("data/autonomy/" + mode + "-attention.npz"))
        require(np.array_equal(w["calibration"], t["calibration"]) and float(w["cut"]) == t["cut"])
        require(t["selection"] == RANKERS[int(w["choice"])])
        ranks = t["validation"]
        require(
            t["selection"] == max(RANKERS, key=lambda k: (ranks[k]["utility"], ranks[k]["rankValue"]))
        )
        require(len(t["generation"]) == 3)
        for name, run in zip(("train", "validation", "calibration"), t["generation"], strict=True):
            require(
                run["mode"] == mode
                and run["split"] == name
                and (run["seed"], run["scenes"]) == SPLITS[name]
            )
            require(
                0 < run["retained"] <= run["faults"] < run["candidates"]
                and run["workers"] == len(run["weights"])
            )
            require(run["sources"] == sources(mode))
            for file, key in run["weights"].items():
                require(Path(file).name == file and file.endswith(".npz"))
                hexd(key)
        q = six_dispatch.verify(mode)
        require(
            q["perWorld"] <= 7.0
            and schedule(mode) == tuple(q[k] for k in ("threshold", "power", "late"))
        )
        print(
            mode,
            t["selection"],
            t["device"],
            "best epoch",
            t["best"],
            "predispatch utility",
            q["reward"],
            flush=True,
        )


def field():
    op = read("operator")
    require(op["nodes"] == 149259 and op["links"] == 135248 and op["residual"] < 1e-5)
    require(
        op["responsive"] > 120000
        and op["witnesses"] > 2500000
        and 0 <= op["lever"][0] <= op["lever"][1] < 1
    )
    require(set(op["digests"]) == {"drain-test.npz", "drain-witness.npz"})
    check_sources({"data/autonomy/" + f: h for f, h in op["digests"].items()})
    full = read("independent-field")
    require(full["templates"] >= 40 and full["peakTemplateError"] <= 1.0e-4)
    require([r["count"] for r in full["trials"]] == [0, 1, 2, 12, 48, 96])
    for row in full["trials"]:
        require(all(0 <= row[k] < 1.0e-8 for k in ("head", "balance", "passive")))
        require(
            row["headBound"] <= 1.200001 and row["driveExcess"] < 1.0e-8 and 0 <= row["flow"] < 1.0e-5
        )
    cross = read("field-parity")
    check_sources(cross["sources"])
    rows = cross["rows"]
    require(
        len(rows) >= 28
        and sum(r["n"] for r in rows) >= 4340688
        and sum(r["direct"] for r in rows) >= 579
    )
    for mode in MODES:
        require({r["noise"] for r in rows if r["mode"] == mode} == {100, 150, 200})
    for r in rows:
        hexd(r["hash"])
        hexd(r["directHash"])
    print(
        "Head limits, finite-volume reference and cross-runtime acquisition fixtures verified.",
        flush=True,
    )


def isolated(proof):
    require(proof["code"] == chamber.fingerprint(selection="six"))
    require(proof["files"] == len(chamber.manifest(selection="six")))
    require(proof["jobLimit"] == 1 and proof["capabilities"] == 0 and proof["packageOptOut"] is False)
    require(
        all(
            proof[k] is True
            for k in (
                "appContainer",
                "outsideDenied",
                "networkDenied",
                "writeDenied",
                "profileRemoved",
            )
        )
    )


def custody():
    d = read("custody")
    require(set(d["evidence"]) == MODES and d["files"] == len(chamber.manifest(selection="six")))
    require(not set(d["excluded"]) & chamber.manifest(selection="six").keys())
    require(
        {
            "app/blind_room.py",
            "app/six_instrument.py",
            "app/challenge_sensor.py",
            "app/blind_judge.py",
            "app/aftercare.py",
        }
        <= set(d["excluded"])
    )
    check_sources(d["sources"])
    for rows in d["evidence"].values():
        six_custody.check(rows)
        for row in rows:
            isolated(row["proof"])
            require(0 < row["requestCount"] <= 204)
            for h in row["trace"].values():
                hexd(h)
    data = read("challenge")
    ref = six_challenge.provenance()
    require(all(data[k] == v for k, v in ref.items()))
    rows = data["cases"]
    require(len(rows) == len(MODES) * len(six_challenge.CASES) and len(rows) >= 32)
    require(
        {(q["mode"], q["variant"]) for q in rows}
        == {(m, v) for m in MODES for v in six_challenge.CASES}
    )
    for q in rows:
        isolated(q["proof"])
        v = q["variant"]
        require(q["preReveal"] and q["replay"] and q["pdfBytes"] > 500)
        require(
            q["pacingTested"] == [1, 2, 5, 10, 0]
            and q["policy"] == VERSION
            and q["pinPolicy"] == "network-v1"
        )
        a = q["audit"]
        require(
            a["reproduced"] and a["values"] == a["matching"] == q["readings"] and not a["different"]
        )
        require((q["forecast"] == "ready") if q["readings"] else (q["forecast"] == "no-data"))
        require(q["hits"] + q["miss"] == q["n"])
        require(q["visits"] <= q["observations"] <= 205 and ("testRun" not in q))
        if v in ("off", "online0"):
            require(not q["readings"] and q["limitations"] == ["no-data"] and not q["visits"])
        if v == "swap":
            require(not q["exact"] and q["matchSource"])
        if v in ("normal", "stable", "change", "clear", "weather"):
            require(q["exact"] and q["matched"])
        if q["coverage"] < 100 or v in ("off", "pauseOff", "physical"):
            require(not q["exact"] and q["status"] in ("partial", "uncertain"))
        s = q["selection"]
        require(q["repeated"] == (v in ("change", "stable")))
        if v in ("change", "stable"):
            require(q["stability"]["detected"] == (v == "change"))
        if v != "physical":
            require(q["instrument"] == "six")
            require(s["generation"] == 6 and s["extraTime"] == 0 and s["extraCost"] == 0)
            require(s["limit"] == MOBILE_LIMIT and 0 <= s["extra"] <= s["limit"])
            if 0 < q["coverage"] < 100:
                require("coverage" in q["limitations"] and s["graphUsed"] and s["telemetry"] > 0)
                require(
                    s["channel"] == "pulse"
                    and q["stations"] == (q["network"] * q["coverage"] + 50) // 100
                )
    print(
        len(rows),
        "signed challenges, verified openings, forecasts, replays and differential fixtures checked.",
        flush=True,
    )


def interface():
    d = read("screens")
    check_sources(d["sources"])
    records = d["trials"]
    require(len(records) >= 14 and {q["lang"] for q in records} == {"en", "zh"})
    require({q["mode"] for q in records} == MODES)
    require({q["kind"] for q in records} >= {"apply", "full", "inline", "bridge"})
    # Stopped feeds and the two-sweep control protocol have no editable noise setting.
    for q in records:
        special = q["exp"] in ("stable", "change", "swap")
        if not q["online"] or special:
            require("noise" not in q)
            require(q["forecast"] == ("ready" if q["online"] else "no-data"))
        else:
            require(q["noise"] == {"noise200": 200, "mixed": 150}.get(q["exp"], 100))
            require(abs(q["selection"]["noise"] - q["noise"] / 100) < 0.19)
    require({q["noise"] for q in records if "noise" in q} == {100, 150, 200})
    require({q["online"] for q in records} >= {0, 37, 100})
    for mode in MODES:
        group = [q for q in records if q["mode"] == mode]
        require({q["lang"] for q in group} == {"en", "zh"})
        require({"full", "apply"} <= {q["kind"] for q in group})
        require({q["online"] for q in group} >= {0, 37, 100})
        require({q["noise"] for q in group if "noise" in q} == {100, 150, 200})
    for q in records:
        require(q["code"] == chamber.fingerprint(selection="six"))
        require(
            q["verified"]
            and q["autoStart"]
            and q["profileRemoved"]
            and not q["errors"]
            and q["screens"] >= 6
            and "room" not in q
        )
        if q["online"] != 100:
            require(not q["exact"])
        if not q["online"]:
            require(not q["readings"] and not q["visits"] and not q["hits"])
        if q["exp"] == "normal":
            require(q["exact"] and q["hits"] == q["truth"])
    bundles = read("exports")
    require(len(bundles) >= 2 and {q["mode"] for q in bundles} == MODES)
    require({(q["mode"], q["channel"]) for q in bundles} == {(m, c) for m in MODES for c in (-6, -7)})
    standard = read("exports-standard")
    require(len(standard) == 2 and {q["mode"] for q in standard} == MODES)
    require(all(q["channel"] is None for q in standard))
    for b in bundles + standard:
        check_sources(b["sources"])
        names = set(b["negativeTests"])
        require(
            {
                "initial-weather-or-load",
                "initial-severity",
                "initial-count",
                "diagnosed-route",
                "diagnosed-pin",
                "opened-pin",
                "saved-position",
                "isolation-ended",
                "policy-cost",
                "expected-gain",
                "forecast-advice",
                "initial-availability",
                "local-clock",
                "unresolved-links",
                "receipt-forecast",
                "bill",
            }
            <= names
        )
        require(len(names) >= 42 and len(names) == len(b["negativeTests"]))
        require(
            b["replayed"]
            and b["files"] >= 340
            and b["observer"] == chamber.fingerprint(selection="six")
        )
        for k in ("archive", "receipt", "sealed"):
            hexd(b[k])
    for b in bundles:
        require(
            len(set(b["negativeTests"])) >= 44
            and {
                "forecast-advice",
                "initial-availability",
                "local-clock",
                "unresolved-links",
                "receipt-forecast",
                "bill",
                "hydraulic-epoch",
                "hydraulic-channel",
            }
            <= set(b["negativeTests"])
        )
    print(
        len(records),
        "two-sided walkthroughs",
        sum(q["screens"] for q in records),
        "inspected frames.",
        flush=True,
    )


def plans():
    cases = read("forecast")
    require(len(cases) == 2 and {s["mode"] for s in cases} == MODES)
    for v in cases:
        m = v["mode"]
        hexd(v["prediction"])
        hexd(v["forecast"])
        require(v["measures"]["match"] and v["measures"]["metrics"]["error"] < 0.001)
        require(max(v["errors"].values()) < 0.001 and len(v["errors"]) >= 5)
        plan = v["decision"]
        require(
            plan["criterion"] == "impact-cost-risk-v1"
            and plan["horizon"] == 30
            and plan["tail"] == 120
        )
        alt = plan["alternatives"]
        require({q["id"] for q in alt} == set(v["errors"]) and alt[0]["id"] == "wait")
        require(
            len(plan["priority"]) == 3 and any(q["id"] == "priority" and q["work"] == 2 for q in alt)
        )
        if m == "drain":
            require("tailored" in v["errors"])
        best = min(alt[1:], key=lambda a: (a["score"], a["cost"], a["delay"], a["id"]))
        require(best["id"] == v["recommendation"] and best["score"] < alt[0]["score"])
        require(not plan["monitor"] and (v["steps"] <= v["tests"] <= 204))
    print("Counterfactual rankings, baseline and post-action ledgers verified.", flush=True)


def verify():
    require(__debug__, "Use the unoptimised portable runtime")
    historical()
    field()
    training()
    plans()
    import six_impact

    outcomes = six_impact.verify()
    require(outcomes["inspections"] == 96 and outcomes["rechecks"] > 0)
    custody()
    interface()
    spec = six_protocol.validate(read("protocol"))
    results = six_stats.run()
    import six_report

    six_report.release()
    import six_tables

    six_tables.render()
    require(set(results["trials"]) == set(spec["tests"]))
    expected = {
        "regression": 3072,
        "placed": 4224,
        "network": 4224,
        "stress": 24576,
        "capacity": 48,
        "layout": 512,
        "correlated": 2048,
    }
    require({k: s["n"] for k, s in results["trials"].items()} == expected)
    require(results["observations"] == sum(expected.values()))
    from replay_six import replay

    for suite in spec["tests"]:
        replay(suite, spec)
    print(results["runs"], "numeric policy runs checked, including all control arms.", flush=True)


if __name__ == "__main__":
    verify()
