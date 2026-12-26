r"""Independent generated exact-set trials for the all-district observer.
Usage: runtime\python\python.exe -I -B -X utf8 tools/city_bench.py
No user configuration files, zone windows, model training or sensor retuning.
"""

import argparse
import hashlib
import json
import time
import math
import numpy as np
from common import ROOT
from city_map import arrays, MODES, MAX_SITES
from city_observer import Analyst
from city_plant import District, Diagnosis


def argument():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=MODES, required=True)
    p.add_argument(
        "--reference",
        action="store_true",
        help="Regenerate the packaged evidence in this local development copy.",
    )
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--size", type=int, default=512)
    a = p.parse_args()
    if a.size < 2:
        p.error("--size must be at least 2")
    return a


def wilson(k, n):
    if not n:
        return [None, None]
    z = 1.959964
    v = k / n
    mid = v + z * z / (2 * n)
    span = z * math.sqrt((v * (1 - v) + z * z / (4 * n)) / n)
    return [round(100 * (mid - sign * span) / (1 + z * z / n), 4) for sign in (1, -1)]


def summary(rows):
    n = len(rows)
    correct = sum(x["exact"] for x in rows)
    z = dict(
        cases=n,
        exact=correct,
        accuracy=round(100 * correct / n, 4),
        ci=wilson(correct, n),
        visits=round(np.mean([x["visits"] for x in rows]), 4),
        visitsMax=max(x["visits"] for x in rows),
        stations=rows[0]["stations"],
        sweeps=2,
        eventsMean=round(np.mean([x["visits"] + 2 for x in rows]), 3),
        uncertain=sum(x["status"] == "uncertain" for x in rows),
        falsePositives=sum(len(x["extra"]) for x in rows),
        missed=sum(len(x["missed"]) for x in rows),
        elapsedMs=round(np.mean([x["elapsed"] for x in rows]), 3),
    )
    if any(x["n"] for x in rows):
        errors = [i for x in rows for i in x["distance"]]
        severity = [i for x in rows for i in x["severity"]]
        if errors:
            z.update(
                xyMedianM=round(np.median(errors), 3),
                xyP95M=round(np.percentile(errors, 95), 3),
                severityMAE=round(np.mean(severity), 3),
            )
    return z


def trial(mode, scenario, seed, separate, *, weak_range=None):
    rng = np.random.default_rng(seed)
    d = arrays(mode)
    n = len(d["a"])
    k = {
        "none": 0,
        "one": 1,
        "two": 2,
        "three": 3,
        "many": int(rng.integers(4, 13)),
        "paired": 6,
        "weak": int(rng.integers(1, 9)),
        "crowd": MAX_SITES,
    }[scenario]
    ix = rng.choice(n, k, replace=False)
    if scenario == "paired":
        ix = d["pairs"][rng.choice(len(d["pairs"]) - 1, 3, False)].ravel()
        degree = rng.integers(60, 101, k)
        degree[::2] = rng.integers(1, 4, 3)
    else:
        degree = rng.integers(1, 101, k)
        if scenario == "weak":
            low, high = weak_range or (1, 4)
            degree = rng.integers(low, 35, k)
            degree[0] = rng.integers(low, high + 1)
    levels = np.zeros(n)
    levels[ix] = degree
    coords = d["mid"].copy()
    coords[ix] += rng.normal(0, 145, (k, 2))
    env = [rng.integers(0, 221)] * n if mode == "drain" else [rng.choice([88, 100, 112])]
    meter = District(mode, levels, env, coords, seed=seed ^ 0xA19136)
    t = time.perf_counter()
    if separate:
        q = Diagnosis(meter)
        try:
            while q.report["pending"]:
                q.step()
            rep = q.report
        finally:
            q.close()
    else:
        observer = Analyst(mode)
        while observer.pending:
            rep = observer.accept(meter.read(observer.pending["site"]))
    elapsed = round((time.perf_counter() - t) * 1000, 3)
    actual = set(map(int, ix))
    found = set(rep["points"])
    hot = {q["i"]: q for q in rep["evidence"] if q.get("point")}
    same = sorted(found & actual & set(hot))
    exact = actual == found and rep["status"] == ("located" if k else "clear")
    from city_map import east

    if exact:
        assert found <= set(hot)
        assert all(hot[i]["visits"] > 0 for i in found)
    assert rep["sweeps"] == 2 and rep["visits"] >= 2
    return dict(
        scenario=scenario,
        seed=seed,
        n=k,
        weakest=int(min(degree, default=0)),
        severity=[round(abs(hot[i]["mu"] - levels[i]), 3) for i in same],
        exact=exact,
        visits=rep["visits"],
        stations=rep["meters"],
        status=rep["status"],
        extra=sorted(found - actual),
        missed=sorted(actual - found),
        elapsed=elapsed,
        isolated=separate,
        distance=[round(float(np.linalg.norm(east(hot[i]["point"]) - coords[i])), 3) for i in same],
    )


def run(args):
    mode = args.mode
    size = args.size
    out = ROOT / ("reports/city" if args.reference else ".run/benchmark")
    out.mkdir(exist_ok=True, parents=True)
    rng = np.random.default_rng(args.seed)
    report = {}
    all_rows = []
    random = []
    for label, count in [
        ("none", max(16, size // 2)),
        ("one", size),
        ("two", size),
        ("three", size),
        ("many", size),
        ("paired", size // 2),
        ("weak", size),
        ("crowd", max(4, size // 32)),
    ]:
        rows = []
        for j in range(count):
            seed = int(rng.integers(0, 2**55))
            rows.append(trial(mode, label, seed, j == 0))
        all_rows.extend(rows)
        if label in ("one", "two", "three", "many"):
            random.extend(rows)
        report[label] = summary(rows)
        print(mode, label, report[label]["exact"], count, report[label]["visits"], flush=True)
    report["random"] = summary(random)
    report["all"] = summary(all_rows)
    name = out / (mode + "-trials.jsonl")
    name.write_text(
        "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in all_rows), encoding="utf8"
    )
    result = dict(
        mode=mode, seed=args.seed, sha256=hashlib.sha256(name.read_bytes()).hexdigest(), groups=report
    )
    (out / (mode + "-blind.json")).write_text(json.dumps(result, indent=2), encoding="utf8")


if __name__ == "__main__":
    run(argument())
