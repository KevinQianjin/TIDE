"""Reproducible strict whole-set benchmark. No fitting and no resampling failures.

The independent cohort has disjoint 58-bit IDs and the original levels,
physical environment, quantization, noise and measurement channels. A
legacy replay has identical underlying first & reverse noise fields. Only
explicitly requested sites ever have a reverse response generated.
"""

import sys
import time
import hashlib
import subprocess
import json
import gzip
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import numpy as np
from common import ROOT

sys.path.insert(0, str(ROOT / "tools"))
from baseline_audit import legacy, legacy_case, make, BANDS
from city_bench import wilson
from active_observer import Active
from adaptive_plant import Instrument, AdaptiveJob
from city_map import arrays, east
from protocol import MAXIMUM_VISITS

CHART = [
    ("none", 2000),
    ("one", 4000),
    ("two", 4000),
    ("three", 4000),
    ("many", 4000),
    ("paired", 1800),
    ("weak", 5000),
    ("crowd", 200),
]
MASTER = 731803446859
FOLDER = ROOT / ".run/adaptive"
SOURCE = [
    "city_observer",
    "active_observer",
    "adaptive_meter",
    "route_value",
    "adaptive_plant",
    "city_meter",
    "city_plant",
    "protocol",
    "bbx/belief",
]


def fingerprint():
    h = hashlib.sha256()
    for k in SOURCE:
        h.update((ROOT / "app" / (k + ".py")).read_bytes())
    return h.hexdigest()


def trials(cohort):
    if cohort == "paired":
        for j, row in enumerate(legacy()):
            yield j, row
        return
    seen = set()
    j = 0
    for imode, mode in enumerate(("supply", "drain")):
        for part, (scenario, n) in enumerate(CHART):
            rng = np.random.default_rng([MASTER, imode, part])
            for r in range(n):
                seed = int(rng.integers(2**57, 2**58))
                assert seed not in seen
                seen.add(seed)
                row = dict(mode=mode, scenario=scenario, seed=seed)
                if scenario == "weak":
                    row["band"] = r % 4
                yield j, row
                j += 1


def fresh(row):
    # Independent draws, same strata and physical placement as the fixed baseline.
    mode = row["mode"]
    d = arrays(mode)
    n = len(d["a"])
    s = row["scenario"]
    seed = row["seed"]
    rng = np.random.default_rng(seed)
    k = {
        "none": 0,
        "one": 1,
        "two": 2,
        "three": 3,
        "many": int(rng.integers(4, 13)),
        "paired": 6,
        "weak": int(rng.integers(1, 9)),
        "crowd": 96,
    }[s]
    ix = rng.choice(n, k, replace=False)
    if s == "paired":
        ix = d["pairs"][rng.choice(len(d["pairs"]) - 1, 3, False)].ravel()
        degree = rng.integers(60, 101, k)
        degree[::2] = rng.integers(1, 4, 3)
    else:
        degree = rng.integers(1, 101, k)
        if s == "weak":
            low, high = BANDS[row["band"]]
            degree = rng.integers(low, 35, k)
            degree[0] = rng.integers(low, high + 1)
    positions = d["mid"][ix] + rng.normal(0, 145, (k, 2))
    forcing = int(rng.integers(0, 221)) if mode == "drain" else int(rng.choice([88, 100, 112]))
    return ix, degree, positions, forcing, seed ^ 0xA19136


def measure(row, profile, matched, separate=False, *, custom=None):
    mode = row["mode"]
    seed = row["seed"]
    scenario = (legacy_case if matched else fresh)(row) if custom is None else custom
    case = make(mode, scenario)
    gate_seed = seed ^ 0x481B92911
    t = time.perf_counter()
    if separate:
        job = AdaptiveJob(case, profile)
        job.instrument = Instrument(case, gate_seed, matched)
        try:
            while job.report["pending"]:
                job.step()
            report = job.report
        finally:
            job.close()
    else:
        driver = Instrument(case, gate_seed, matched)
        a = Active(mode, profile, compact=True)
        while a.pending:
            site = a.pending["site"]
            ask = a.selected if site == -2 else list(a.gates.items()) if site == -3 else None
            report = a.accept(driver.read(site, ask, True))
        assert max(a.visits.values(), default=0) <= MAXIMUM_VISITS
    elapsed = time.perf_counter() - t
    truth = set(map(int, scenario[0]))
    found = set(report["points"])
    hot = {q["i"]: q for q in report["evidence"] if q.get("point")}
    same = sorted(truth & found & set(hot))
    exact = truth == found and report["status"] == ("located" if truth else "clear")
    if exact:
        assert found <= set(hot) and all(hot[i]["visits"] for i in found)
        assert report["confidence"] >= 0.95 and report["omitted"] <= 0.005
    assert report["steps"] <= report["budget"] == 204
    assert report["channels"] == report["meters"] + report["reverse"] + report["gates"]
    assert abs(report["cost"] - 3.6 * report["channels"] - 4.6 * report["visits"]) < 0.001
    assert sum(q["visits"] for q in report["fleet"]["units"]) == report["visits"]
    result = dict(
        mode=mode,
        seed=seed,
        scenario=row["scenario"],
        n=len(truth),
        weakest=int(min(scenario[1], default=0)),
        band=row.get("band"),
        exact=exact,
        isolated=separate,
        status=report["status"],
        visits=report["visits"],
        stations=report["meters"],
        reverse=report["reverse"],
        gate=report["gates"],
        sentinels=report["sentinels"],
        spared=report["protected"],
        cost=report["cost"],
        steps=report["steps"],
        fallback=report["scope"]["fallback"],
        skip=round(report["scope"]["skippedRisk"], 9),
        confidence=report["confidence"],
        omitted=report["omitted"],
        km=report["fleet"]["km"],
        minutes=report["fleet"]["elapsed"],
        elapsedMs=round(1000 * elapsed, 3),
        missed=sorted(truth - found),
        extra=sorted(found - truth),
        severity=[round(abs(hot[i]["mu"] - case.levels[i]), 3) for i in same],
        distance=[round(float(np.linalg.norm(east(hot[i]["point"]) - case.coords[i])), 3) for i in same],
    )
    if matched:
        result.update(oldExact=row["exact"], oldVisits=row["visits"])
    return result


def metrics(rows):
    n = len(rows)
    success = sum(q["exact"] for q in rows)

    def avg(field):
        return round(sum(r[field] for r in rows) / n, 5)

    e = [v for r in rows for v in r["distance"]]
    se = [v for r in rows for v in r["severity"]]
    stations = sum(r["stations"] for r in rows)
    rev = sum(r["reverse"] for r in rows)
    attempts = sum(r["gate"] for r in rows)
    stationShare = (stations + rev + attempts) / (stations * 2)
    z = dict(
        cases=n,
        exact=success,
        accuracy=round(100 * success / n, 5),
        ci=wilson(success, n),
        uncertain=sum(q["status"] == "uncertain" for q in rows),
        missed=sum(len(q["missed"]) for q in rows),
        extra=sum(len(q["extra"]) for q in rows),
        visits=avg("visits"),
        maxVisits=max(q["visits"] for q in rows),
        reversePct=round(100 * rev / stations, 5),
        stationPct=round(100 * stationShare, 5),
        gates=avg("gate"),
        sentinels=avg("sentinels"),
        cost=avg("cost"),
        steps=avg("steps"),
        maxSteps=max(q["steps"] for q in rows),
        fallback=sum(r["fallback"] for r in rows),
        spared=avg("spared"),
        km=avg("km"),
        minutes=avg("minutes"),
        maxSkip=max(r["skip"] for r in rows),
        elapsedMs=avg("elapsedMs"),
        isolated=sum(q["isolated"] for q in rows),
    )
    if se:
        z.update(severityMAE=round(float(np.mean(se)), 5), xy95=round(float(np.percentile(e, 95)), 4))
    if "oldExact" in rows[0]:
        z.update(
            oldVisits=avg("oldVisits"),
            oldCorrect=sum(q["oldExact"] for q in rows),
            gained=sum(q["exact"] and not q["oldExact"] for q in rows),
            lost=sum(q["oldExact"] and not q["exact"] for q in rows),
        )
    return z


def summarise(rows):
    result = {}
    for key in ("supply", "drain"):
        subset = [q for q in rows if q["mode"] == key]
        if not subset:
            continue
        bag = {
            "all": subset,
            "primary": [r for r in subset if r["band"] is None],
            "additional": [r for r in subset if r["band"] is not None],
        }
        for label, _ in CHART:
            bag[label] = [q for q in subset if q["scenario"] == label]
        for i, (lo, hi) in enumerate(BANDS):
            bag[f"weak{lo}-{hi}"] = [q for q in subset if q["band"] == i]
        for i in range(1, 5):
            bag[f"count{i}{'+' if i == 4 else ''}"] = [q for q in subset if min(4, q["n"]) == i]
        result[key] = {k: metrics(v) for k, v in bag.items() if v}
    result["both"] = metrics(rows)
    return result


def name(opt):
    return opt.cohort + "-" + opt.profile


def block(opt, j):
    return FOLDER / f"{name(opt)}-{opt.workers}-{j}.jsonl"


def shard(opt):
    FOLDER.mkdir(exist_ok=True, parents=True)
    seen = set()
    tag = fingerprint()
    total = fail = 0
    with block(opt, opt.shard).open("w", encoding="utf8") as f:
        for j, row in trials(opt.cohort):
            if j >= opt.size:
                break
            group = (row["mode"], row["scenario"], row.get("band"))
            once = group not in seen
            seen.add(group)
            if j % opt.workers != opt.shard:
                continue
            report = measure(row, opt.profile, opt.cohort == "paired", once)
            if once:
                timing = report["elapsedMs"]
                other = measure(row, opt.profile, opt.cohort == "paired", False)
                for r in (other, report):
                    r.pop("isolated")
                    r.pop("elapsedMs")
                assert other == report, (row, other, report)
                report["isolated"] = True
                report["elapsedMs"] = timing
            f.write(json.dumps(dict(report, key=j), separators=(",", ":")) + "\n")
            total += 1
            fail += int(not report["exact"])
            if total % 100 == 0:
                f.flush()
    assert tag == fingerprint()
    print(opt.shard, total, fail, flush=True)


def execute(opt):
    src = fingerprint()
    begin = time.perf_counter()

    def launch(j):
        subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-X",
                "utf8",
                "-u",
                __file__,
                "--cohort",
                opt.cohort,
                "--profile",
                opt.profile,
                "--workers",
                str(opt.workers),
                "--shard",
                str(j),
                "--size",
                str(opt.size),
            ],
            check=True,
            cwd=ROOT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    if not opt.merge:
        with ThreadPoolExecutor(opt.workers) as pool:
            tasks = [pool.submit(launch, j) for j in range(opt.workers)]
            for p in as_completed(tasks):
                p.result()
    assert fingerprint() == src
    rows = sorted(
        [
            json.loads(line)
            for j in range(opt.workers)
            for line in block(opt, j).read_bytes().splitlines()
        ],
        key=lambda r: r["key"],
    )
    expected = [q for j, q in trials(opt.cohort) if j < opt.size]
    assert len(rows) == len(expected) and len({r["seed"] for r in rows}) == len(rows)
    for j, (a, b) in enumerate(zip(rows, expected)):
        assert (
            a["key"] == j
            and a["seed"] == b["seed"]
            and a["mode"] == b["mode"]
            and a["scenario"] == b["scenario"]
        )
    full = len(rows) == (11816 if opt.cohort == "paired" else 50000)
    if opt.reference and not full:
        raise ValueError("Partial sets cannot be references")
    output = ROOT / "reports/adaptive" if opt.reference else FOLDER
    output.mkdir(parents=True, exist_ok=True)
    dest = output / (name(opt) + ".jsonl.gz")
    dest.write_bytes(
        gzip.compress(
            ("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows)).encode(),
            compresslevel=7,
            mtime=0,
        )
    )
    stats = summarise(rows)
    result = dict(
        cohort=opt.cohort,
        profile=opt.profile,
        code=src,
        workers=opt.workers,
        seed=MASTER if opt.cohort == "fresh" else None,
        sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),
        seconds=round(time.perf_counter() - begin, 2),
        cases=len(rows),
        tables=stats,
    )
    (output / (name(opt) + ".json")).write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    for mode in ("supply", "drain"):
        if mode in stats:
            print(mode, stats[mode]["all"], stats[mode].get("crowd", {}).get("visits"), flush=True)
    print("seconds", result["seconds"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", choices=["selective", "adaptive"], default="adaptive")
    parser.add_argument("--cohort", choices=["paired", "fresh"], default="paired")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--shard", type=int, default=None)
    parser.add_argument("--size", type=int, default=50000)
    parser.add_argument("--merge", action="store_true")
    parser.add_argument("--reference", action="store_true")
    opt = parser.parse_args()
    if opt.shard is not None:
        shard(opt)
    else:
        execute(opt)
