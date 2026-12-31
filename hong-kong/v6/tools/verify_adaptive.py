"""Recompute V4 evidence from row data and immutable solver fingerprints.
Run with the included interpreter. No network, CUDA or training cache needed.
"""

import sys
import hashlib
import gzip
import json
from collections import Counter
from common import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import adaptive_bench as controlled
import sparse_bench
import transfer_bench
import offline_policy
import evolution_validation
import control_validation
from city_verify import require

EVIDENCE = ROOT / "reports/adaptive"


def read(name):
    return json.loads((EVIDENCE / (name + ".json")).read_bytes())


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def rows(name, compressed=False):
    report = read(name)
    packed = (EVIDENCE / (name + ".jsonl.gz")).read_bytes()
    plain = gzip.decompress(packed)
    require(
        digest(packed if compressed else plain)
        == report.get("sha256", report.get("uncompressedSHA256")),
        name + " trial hash",
    )
    return report, [json.loads(q) for q in plain.splitlines()]


def active():
    original = read("baseline-failures")
    for name, h in original["archives"].items():
        require(digest((ROOT / "reports/city" / name).read_bytes()) == h, "Baseline " + name)
    prior = set()
    for name, count in [
        ("paired-selective", 11816),
        ("paired-adaptive", 11816),
        ("fresh-adaptive", 50000),
        ("stress", 1024),
    ]:
        report, trials = rows(name, True)
        seeds = {q["seed"] for q in trials}
        require(report["code"] == controlled.fingerprint(), name + " changed engine")
        require(len(trials) == len(seeds) == report["cases"] == count, name + " cohort")
        if name == "paired-adaptive":
            require(seeds == prior, "Matched pairing")
        else:
            require(not prior.intersection(seeds), name + " reused seeds")
        prior.update(seeds)
        for q in trials:
            require(
                q["exact"]
                == (
                    not (q["missed"] or q["extra"])
                    and q["status"] == ("located" if q["n"] else "clear")
                ),
                name + " exact-set grading",
            )
            require(
                q["visits"] <= q["steps"] <= 204 and q["reverse"] <= q["stations"], name + " budget"
            )
            expected = 3.6 * (q["stations"] + q["reverse"] + q["gate"]) + 4.6 * q["visits"]
            require(abs(expected - q["cost"]) < 0.001, name + " cost")
            if q["exact"]:
                require(q["confidence"] >= 0.95 and q["omitted"] <= 0.005, name + " stop")
        if name == "stress":
            tables = {
                m: {
                    c: controlled.metrics(
                        [r for r in trials if r["scenario"] == c and r["mode"] == m]
                    )
                    for c in ("minimum", "weakestSensors", "masked", "concentrated")
                }
                for m in ("supply", "drain")
            }
        else:
            for (idx, q), r in zip(controlled.trials(report["cohort"]), trials, strict=True):
                require(
                    idx == r["key"] and all(q[k] == r[k] for k in ("mode", "seed", "scenario")),
                    name + " IDs",
                )
                if "oldExact" in r:
                    require(
                        q["exact"] == r["oldExact"] and q["visits"] == r["oldVisits"],
                        name + " original",
                    )
            tables = controlled.summarise(trials)
        require(tables == report["tables"], name + " statistics")
        if name == "fresh-adaptive":
            for mode in ("supply", "drain"):
                a = tables[mode]["all"]
                require(
                    a["accuracy"] >= 99.9 and a["reversePct"] <= 20 and a["stationPct"] <= 60,
                    "V4 objectives",
                )
                require(tables[mode]["crowd"]["visits"] <= 160, "96-site budget")
        print(
            name,
            sum(r["exact"] for r in trials),
            "/",
            len(trials),
            "cost and full-set scores verified",
            flush=True,
        )


def sparse():
    for name, fn, count in [("sparse", sparse_bench, 2048), ("transfer", transfer_bench, 2432)]:
        report, trials = rows(name)
        fps = fn.sources() if name == "transfer" else fn.fingerprint()
        require(report["sources"] == fps, name + " engine")
        require(
            len(trials) == count
            and len({(r["mode"], r["j"], r["coverage"], r["offline"]) for r in trials}) == count,
            name + " device matrix",
        )
        for r in trials:
            truth = set(r["truth"])
            require(len(truth) == r["n"], "Labels")
            methods = r["methods"].values() if name == "sparse" else (r["control"], r["production"])
            require(len({p["remote"] for p in methods}) == 1, name + " shared telemetry")
            for p in methods:
                found = set(p["points"])
                tested = set(p["checks"])
                require(
                    set(p["at24"]) <= set(p["checks"][:24]) and found <= tested, name + " evidence"
                )
                require(
                    len(p["checks"]) == p["visits"] <= 203
                    and max(Counter(p["checks"]).values()) <= 3,
                    name + " visits",
                )
                require(
                    p["status"] == ("partial" if found else "uncertain") and p["unknown"] > 0,
                    name + " unobserved",
                )
                require(
                    p["tp"] == len(found & truth)
                    and p["fp"] == len(found - truth)
                    and p["miss"] == len(truth - found)
                    and p["match"] == int(bool(truth) and found == truth)
                    and p["tp24"] == len(truth & set(p["at24"]))
                    and p["fp24"] == len(set(p["at24"]) - truth),
                    name + " per-site grades",
                )
        require(fn.aggregate(trials) == report["metrics"], name + " paired bootstrap")
        print(name, len(trials), "paired sensor configurations verified", flush=True)
    for mode in ("supply", "drain"):
        t = read(mode + "-training")
        require(
            t["sha256"] == digest((ROOT / "data/adaptive" / (mode + "-gnn.npz")).read_bytes()),
            "Graph weights",
        )
        require(
            t["fitScenes"] == 96
            and t["validationScenes"] == 16
            and t["inferenceParityMax"] < 0.001,
            "Graph fit",
        )
    require(
        read("rating-validation")["sha256"]
        == digest((ROOT / "data/physics/ratings.npz").read_bytes()),
        "Rating weights",
    )
    info = read("transfer-physics")
    for m in ("supply", "drain"):
        a = info[m + "-transfer"]["rows"]
        require(len(a) == 256 and all(q["ok"] for q in a), "Locked field inputs")
    report, trials = rows("policy")
    for mode, r in report["models"].items():
        for split in ("validation", "holdout"):
            cases = [q for q in trials if q["mode"] == mode and q["split"] == split]
            require(r[split] == offline_policy.summarise(cases), "Policy ablation")
    print("Graph weights and offline policy evaluation verified", flush=True)


def hydraulics():
    for name in ("evolution-paired", "evolution"):
        r = read(name)
        require(
            r["source"] == digest((ROOT / "app/evolution.py").read_bytes()),
            "Particle filter source",
        )
        require(r["metrics"] == evolution_validation.aggregate(r["cases"]), "Local dynamics")
    for name, size in (("district", 694), ("reference", 694), ("local", 25)):
        info = read("swmm-" + name)
        table = info["rows"]
        require(
            len(table) == size and all(q["ok"] and abs(q["error"]) < 0.1 for q in table),
            "Storage continuity",
        )
        w = sum(q["inflow"] * abs(q["error"]) for q in table) / sum(q["inflow"] for q in table)
        require(
            abs(info["weightedAbsolute"] - w) < 1e-10
            and max(abs(q["error"]) for q in table) == info["maxAbsolute"],
            "Storage weights",
        )
        if size == 694:
            require(
                sum(q["segments"] for q in table) == 135248
                and sum(q["groups"] for q in table) == 16918,
                "Coverage",
            )
    cv = read("cv-build")
    require(
        cv["extension"] == digest((ROOT / "native/control_volume.inc").read_bytes()),
        "Volume extension",
    )
    require(
        cv["binary"] == digest((ROOT / "runtime/native/tide_cv.dll").read_bytes()), "Volume build"
    )
    for name in ("cv-local", "cv-district"):
        r = read(name)
        require(r["sha256"] == cv["binary"], "Numerical build")
        local = name == "cv-local"
        groups = [[q["samples"][k] for q in r["rows"]] for k in range(3)] if local else [r["rows"]]
        for i, g in enumerate(groups):
            expected = r["summary"][i] if local else r["summary"]
            require(expected == control_validation.summarize(g), "Numerical aggregation")
            for q in g:
                diff = abs(q["initial"] + q["inflow"] - q["outlet"] - q["volume"] - q["final"])
                require(
                    diff <= q["maxResidualM3"] + 1e-8
                    and q["ok"] == (max(abs(q["error"]), q["maxResidualPct"]) < 0.1),
                    "Water balance",
                )
    print(
        "Conditional forecasts, stock storage and experimental routing ledgers verified", flush=True
    )


def verified_challenges():
    """Check recorded acceptance evidence without starting a server or recreating a profile."""
    import struct
    import availability_bench as availability
    import chamber
    from receipts import statement, verify as verify_signature

    proof = read("availability")
    code = chamber.fingerprint()
    source = digest((ROOT / "app/challenge_sensor.py").read_bytes())
    require(proof["code"] == code and proof["instrument"] == source, "Station evidence sources")
    require(
        proof["master"] == availability.MASTER
        and proof["shape"] == list(availability.GRID)
        and proof["worldsPerNetwork"] == 48
        and proof["tests"] == len(proof["rows"]) == 1056,
        "Availability series",
    )
    require(availability.aggregate(proof["rows"]) == proof["metrics"], "Availability grades")
    import noise_check
    import noise_replay

    # Preserve the exact archived explanation source AND check the
    # installed implementation against the newly reproduced 144 rows.
    noise_replay.verify()

    stress = read("noise")
    require(
        stress["sources"] == noise_replay.sources()
        and stress["seed"] == noise_check.SEED
        and len(stress["rows"]) == 144
        and noise_check.summarize(stress["rows"]) == stress["metrics"],
        "Paired noise checks",
    )
    parity = read("browser-parity")
    require(
        parity["implementation"] == digest((ROOT / "ui/blindDevice.js").read_bytes())
        and parity["independent"] == source,
        "Private meter pair",
    )
    require(
        parity["percentages"] == [0, 1, 8, 25, 37, 50, 75, 99, 100]
        and set(parity["bulletins"]) == {"archive3", "archive", "gauge", "archive4"},
        "Private meter inputs",
    )
    require(
        len(parity["publicSignatures"]) == 2
        and {r["mode"]: r["count"] for r in parity["publicSignatures"]}
        == parity["matched"]
        == {"supply": 597595, "drain": 5388669},
        "Matched scalar readings",
    )
    require(
        {r["mode"]: r["stress"] for r in parity["publicSignatures"]}
        == parity["stress"]
        == {"supply": {"150": 142138, "200": 142138}, "drain": {"150": 866008, "200": 866008}},
        "High-noise parity counts",
    )
    for r in parity["publicSignatures"]:
        verify_signature(
            r["public"],
            statement("a" * 32, "measure", "0" * 64, digest(b"[1,2,3]")),
            r["signature"],
        )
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
            and p["files"] == len(chamber.manifest())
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
            require(
                why == (["interrupted"] if v == "pauseOff" else ["no-data"]), "Interrupted feed"
            )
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
    integrity, geometry = read("integrity"), read("routes")
    for group in (integrity, geometry):
        for filename, expected in group["sources"].items():
            path = (ROOT / filename).resolve()
            require(
                path.is_relative_to(ROOT) and digest(path.read_bytes()) == expected,
                "Evidence dependency " + filename,
            )
    require(
        len(integrity["cases"]) == 2
        and {q["mode"] for q in integrity["cases"]} == {"supply", "drain"},
        "Two archived openings",
    )
    checks = set(
        """public-network commitment locked-diagnosis explanation measurement request decision event-order
        judge-ack display-event frame-hash forecast minute opened-answer grade sealed-noise noise-grade
        receipt-identity receipt-seal receipt-lock receipt-forecast""".split()
    )
    for row in integrity["cases"]:
        require(
            row["unchanged"]
            and row["forecast"] == "ready"
            and set(row["rejected"]) == checks
            and len(row["rejected"]) == len(checks),
            "Tamper tests",
        )
    require(
        len(geometry["rows"]) == 2 and {q["mode"] for q in geometry["rows"]} == {"supply", "drain"},
        "Route test coverage",
    )
    for q in geometry["rows"]:
        mode = q["mode"]
        expected = (61743, 966, 1506) if mode == "supply" else (135248, 0, 3299)
        require(
            (q["projected"], q["connectors"], q["clicks"]) == expected
            and q["total"] == q["projected"] + q["connectors"]
            and q["outside"] == 0
            and q["tested"] == q["clicks"]
            and 0 <= q["peaks"] <= 0.02
            and 0 <= q["peakMarker"] <= 0.02
            and q["sha256"] == digest((ROOT / "data/city" / (mode + ".json.gz")).read_bytes()),
            "Route-only markers",
        )
    info = read("atlas")
    buf = (ROOT / "web/atlas.bin").read_bytes()
    require(info["bytes"] == len(buf) and info["sha256"] == digest(buf), "Private atlas hash")
    keys = set()
    offset = 0
    while offset < len(buf):
        z, x, y, n = struct.unpack_from("<IIII", buf, offset)
        offset += 16
        require(
            8 <= z <= 13
            and offset + n <= len(buf)
            and n > 0
            and gzip.decompress(buf[offset : offset + n]),
            "Atlas record",
        )
        require((z, x, y) not in keys, "Repeated tile")
        keys.add((z, x, y))
        offset += n
    require(len(keys) == info["tiles"] == 228 and offset == len(buf), "Private atlas coverage")
    check = read("independent-review")
    d, m = check["direct"], check["monitor"]
    pairs = list(zip(d["truth"], d["estimates"], strict=True))
    require(
        len(pairs) == 18
        and sum((x > 0) == (y > 0) for x, y in pairs) == d["presenceMatches"]
        and sum(x == y for x, y in pairs) == d["exactLevels"],
        "Arithmetic check",
    )
    rows = m["samples"]
    require(
        len(rows) == 16
        and all(t["exceeds"] == (t["z"] > 6.7) for t in rows)
        and sum(t["detectedByReviewer"] == t["exceeds"] for t in rows) == m["calculationMatches"],
        "Monitor rule",
    )
    change = [t for t in rows if len(set(t["levels"])) > 1]
    require(
        len(change) == m["actualChanges"]
        and sum(t["exceeds"] for t in change) == m["thresholdHits"]
        and [t["x"][0] for t in change if not t["exceeds"]] == m["misses"],
        "Change sensitivity",
    )
    print(
        "1,056 availability trials, 32 isolated challenge logs, 42 rejections, route markers, meter parity and atlas verified",
        flush=True,
    )


def verify():
    if not __debug__:
        raise ValueError("Run without optimisation")
    active()
    sparse()
    hydraulics()
    verified_challenges()
    from scene_verify import verify as verify_scene

    verify_scene()


if __name__ == "__main__":
    verify()
