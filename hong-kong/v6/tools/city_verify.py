"""Checks specific to the integrated district. Invoked by tools/verify.py after the hash checks."""

from __future__ import annotations

import gzip
import json
import hashlib
from pathlib import Path
from collections import Counter
from fractions import Fraction

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "city"
RESULTS = ROOT / "reports" / "city"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(name):
    return json.loads((RESULTS / name).read_bytes())


def validate_topology(mode):
    summary = read(mode + ".json")
    with gzip.open(DATA / (mode + ".json.gz")) as source:
        geo = json.load(source)
    require(geo["mode"] == mode and geo["version"] == 3 and geo["summary"] == summary, "Geo metadata")
    links = geo["links"]
    n = summary["links"]
    m = summary["nodes"]
    require(
        len(links) == len({e["id"] for e in links}) == n and len(geo["nodes"]) == m, "Network cardinality"
    )
    require(Counter(e["k"] for e in links) == summary["classes"], "Link provenance")
    require(all(len(e["g"]) >= 2 and 0 <= e["n"] < len(geo["names"]) for e in links), "Missing geometry")
    with np.load(DATA / (mode + ".npz"), allow_pickle=False) as src:
        a, b = src["a"], src["b"]
        require(all(np.isfinite(src[k]).all() for k in src.files), "Non-finite network data")
        require(min(a.min(), b.min()) >= 0 and max(a.max(), b.max()) < m, "Bad endpoints")
        for key in ("a", "b"):
            require(np.array_equal(src[key], [e[key] for e in links]), key)
        require(np.all(src["length"] > 0), "Invalid path lengths")
        loops = {links[i]["id"] for i in np.flatnonzero(a == b)}
        require(
            loops == ({"SBP1001390", "SBP4001069"} if mode == "drain" else set()),
            "Unexpected self-return",
        )
        require(all(links[i].get("f", 0) & 512 for i in np.flatnonzero(a == b)), "Unmarked self-return")
        require(len(summary["districts"]) == 18, "Missing district")
        regions = Counter(e["region"] for e in links)
        require(
            set(regions) == set(range(18))
            and all(regions[i] == v["links"] > 0 for i, v in enumerate(summary["districts"])),
            "District counts",
        )
        with np.load(DATA / (mode + "_spatial.npz"), allow_pickle=False) as search:
            require(np.array_equal(np.unique(search["ix"]), np.arange(n)), "Spatial coverage")
            require(
                np.array_equal(np.unique(search["keys"]), np.arange(len(search["u"]))), "Spatial postings"
            )
            require(np.all(np.diff(search["offset"]) >= 0), "Grid index order")
        graph = [set() for _ in range(m)]
        for i, j in zip(a, b):
            graph[i].add(int(j))
            graph[j].add(int(i))
        parts = np.full(m, -1, dtype=int)
        count = 0
        for k in range(m):
            if parts[k] >= 0:
                continue
            stack = [k]
            parts[k] = count
            while stack:
                node = stack.pop()
                for v in graph[node]:
                    if parts[v] >= 0:
                        continue
                    parts[v] = count
                    stack.append(v)
            count += 1
        require(count == summary["components"], "Graph components")
        if mode == "supply":
            require(count == 1 and n == 62709 and n - m + 1 == summary["loops"] == 6548, "Supply loops")
            require(len(set(src["feed"])) == 179, "Supply boundaries")
        else:
            require(
                n == 135248 and count == 16918 and np.bincount(parts[a]).max() == 1004,
                "Drainage components",
            )
            require(np.all(src["component"][a] == src["component"][b]), "Cross-partition reach")
            require(len(set(src["component"])) == count, "Component count mismatch")
            require((np.bincount(a, minlength=m) == 0).sum() == summary["openEnds"], "Terminal count")
            require(
                abs(float(src["area"].sum()) * 1e-6 - summary["catchKm2"]) <= 0.00005, "Contributing area"
            )
            ix = {e["id"]: j for j, e in enumerate(links)}
            require(b[ix["SWD1018678"]] == a[ix["SWD1018680"]], "Former cut")
        with np.load(DATA / (mode + "_survey.npz"), allow_pickle=False) as meter:
            require(set(meter.files) == {"scale", "mid", "pairs"}, "Unexpected meter metadata")
            require(all(np.array_equal(src[k], meter[k]) for k in meter.files), "Meter mismatch")
            pairs = meter["pairs"].ravel()
            require(np.array_equal(np.sort(pairs[pairs >= 0]), np.arange(n)), "Incomplete coverage")
    print(mode, n, "links", m, "nodes", count, "components")


def validate_trials(mode):
    report = read(mode + "-blind.json")
    raw = (RESULTS / (mode + "-trials.jsonl")).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == report["sha256"], "Raw trial checksum")
    trials = [json.loads(row) for row in raw.splitlines()]
    require(len(set(t["seed"] for t in trials)) == len(trials) == 3860, "Repeated or missing trials")
    for t in trials:
        correct = t["status"] == ("located" if t["n"] else "clear") and not (t["extra"] or t["missed"])
        require(
            t["exact"] == correct
            and t["visits"] >= 2
            and t["stations"] == (67624 if mode == "drain" else 31355),
            "Invalid exact-set grade",
        )
        if correct:
            require(len(t["distance"]) == len(t["severity"]) == t["n"], "Missing location estimate")
    for key, summary in report["groups"].items():
        group = (
            trials
            if key == "all"
            else [
                t
                for t in trials
                if (
                    t["scenario"] in ("one", "two", "three", "many")
                    if key == "random"
                    else t["scenario"] == key
                )
            ]
        )
        k = sum(t["exact"] for t in group)
        n = len(group)
        require(
            n == summary["cases"]
            and k == summary["exact"]
            and round(100 * k / n, 4) == summary["accuracy"],
            key + " accuracy",
        )
        require(
            float(round(Fraction(sum(t["visits"] for t in group), n), 4)) == summary["visits"],
            key + " visits",
        )
        require(
            sum(t["status"] == "uncertain" for t in group) == summary["uncertain"], key + " confidence"
        )
        require(
            sum(len(t["extra"]) for t in group) == summary["falsePositives"]
            and sum(len(t["missed"]) for t in group) == summary["missed"],
            "False alarms / misses",
        )
        if key not in {"all", "random"}:
            require(any(t["isolated"] for t in group), "No subprocess case")
        distances = [v for t in group for v in t["distance"]]
        if distances:
            require(round(float(np.percentile(distances, 95)), 3) == summary["xyP95M"], "Map errors")
    print(mode, "strict exact sets", report["groups"]["all"]["exact"], "/", len(trials))


def validate(checked):
    must = [
        "native/city.c",
        "runtime/native/city.dll",
        "app/metropolis.py",
        "web/tide.html",
        "web/tide.js",
        "web/blindRemote.js",
        "web/adaptive.css",
        "web/blind.css",
        "web/atlas.bin",
        "web/city.css",
        "web/relief.webp",
        "web/reservoirs.json",
        "web/focus.json",
        "app/city_surface.py",
        "data/HongKong.mbtiles",
        "data/raw/sheets.json",
        "data/raw/waterworks-2025.geojson",
        "tools/city_evidence.py",
        "tests/test_metropolis.py",
    ]
    require(all(ROOT / p in checked for p in must), "District runtime incomplete")
    require("-m metropolis" in (ROOT / "START.bat").read_text(encoding="ascii"), "Wrong entry point")
    require(all(x in checked for x in DATA.glob("*") if x.is_file()), "Missing district asset")
    for mode in ("supply", "drain"):
        validate_topology(mode)
        validate_trials(mode)
    _, _, w, h = json.loads((DATA / "projection.json").read_bytes())["grid"]
    with (
        np.load(DATA / "terrain.npz", allow_pickle=False) as raster,
        np.load(DATA / "basins.npz", allow_pickle=False) as basin,
    ):
        require(
            raster["elevation"].shape == raster["flags"].shape == basin["basin"].shape == (h, w),
            "Surface grid",
        )
    coordinates = read("map-cases.json")
    for mode, stats in coordinates["summary"].items():
        group = [q for q in coordinates["cases"] if q["mode"] == mode]
        require(len(group) == stats["cases"] == 32, "Map-case count")
        shapes = {
            (pattern, n)
            for pattern in ("towns", "boundary", "crowded", "scattered")
            for n in (4, 13, 18, 24, 48, 72, 95, 96)
        }
        require({(q["pattern"], q["n"]) for q in group} == shapes, "Map-case coverage")
        require(sum(q["n"] for q in group) == stats["numPins"] == 1480, "Map pin total")
        require(sum(q["exact"] for q in group) == stats["exact"], "Map exact scores")
        errors = [v for q in group for v in q["errorMeters"]]
        require(
            len(errors) == stats["estimated"]
            and round(float(np.percentile(errors, 95)), 3) == stats["p95ErrorM"],
            "Map precision",
        )
        require(
            all(
                (q["status"] == "located" and not q["missed"] and not q["extra"]) == q["exact"]
                for q in group
            ),
            "Map grades",
        )
        print(mode, "live map cases", stats["exact"], "/", stats["cases"])
    eng = read("engineering.json")
    require(
        eng["localizedRain"]["blocked"]["downstreamLps"] == 0
        and eng["localizedRain"]["intact"]["downstreamLps"] > 0,
        "Downstream isolation",
    )
    require(
        eng["remotePressure"]["dropM"] > 0 and eng["remotePressure"]["distanceM"] > 5000,
        "Supply coupling",
    )
    require(
        {(s["mode"], s["count"]) for s in eng["scenarios"]}
        == {(k, n) for k in ("supply", "drain") for n in (0, 4, 18, 96)},
        "Stress coverage",
    )
    require(
        max(m["error"] for s in eng["scenarios"] for m in s["results"].values())
        == eng["maximumBalanceFraction"]
        < 0.001,
        "Primary budget",
    )
    require(
        all(
            v["exact"] and (not v["count"] or v["recheck"]["points"] == v["residualAfterFirstAction"])
            for v in eng["scenarios"]
        ),
        "Full-size diagnosis and recheck",
    )
    for k in ["localizedRain", "remotePressure"]:
        require(len(set(eng[k]["districts"])) == 2, k + " must cross a district boundary")
    for file in ("wave-check.json", "refined.json"):
        r = read(file)
        rows = [c for c in r["cases"] if "wave" in c]
        require(r["runs"] == len(r["cases"]) == 25 and r["finished"] == len(rows), "SWMM checks")
        require(sum(abs(c["error"]) < 0.1 for c in rows) == r["passedContinuity"], "Continuity grades")
        require(
            sum(
                abs(c["wave"] - c["approximate"]) > max(5, 0.2 * max(c["wave"], c["approximate"]))
                for c in rows
            )
            == r["divergent"],
            "Spill grades",
        )
    audit = read("district-swm.json")
    single = read("district-single.json")
    require(single["scenario"] == audit["scenario"], "Different inputs")
    for field in ("groups", "segments", "junctions", "warnings"):
        require(single[field] == audit[field] == sum(r[field] for r in audit["rows"]), field)
    require(sum(not r["ok"] for r in audit["rows"]) == audit["failed"], "SWMM batch accounting")
    require(
        all((abs(r["error"]) < 0.1) == r["ok"] for r in audit["rows"] + [single]), "SWMM continuity flag"
    )
    total = sum(t["inflow"] for t in audit["rows"])
    weighted = sum(abs(t["error"]) * t["inflow"] for t in audit["rows"]) / total
    signed = sum(t["error"] * t["inflow"] for t in audit["rows"]) / total
    require(
        round(weighted, 5) == audit["error"] and round(signed, 5) == audit["signed"], "Weighted errors"
    )
    require(
        audit["batches"] == audit["total"] == audit["done"] == len(audit["rows"]) == 694, "SWMM coverage"
    )
    require(audit["ok"] == all(r["ok"] for r in audit["rows"]), "SWMM pass flag")
    require(single["segments"] == 135248 and single["groups"] == 16918, "SWMM territory")
    require(abs(single["approximate"] - audit["approximate"]) <= 0.05, "Reference spill total")
    require(abs(single["inflow"] - total) < 0.01, "Forcing under partition")
    require(round(sum(r["wave"] for r in audit["rows"]), 2) == audit["wave"], "SWMM spill")
    require(abs(single["wave"] - audit["wave"]) < 0.001 * max(1, single["wave"]), "SWMM partition drift")
    print("Primary ledger max relative error", eng["maximumBalanceFraction"])
    print(
        "Independent SWMM comparison",
        audit["failed"],
        "of",
        audit["batches"],
        "batches outside 0.1% continuity. This is an uncalibrated simulation.",
    )
