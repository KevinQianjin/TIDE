"""Offline numerical audit. Do not feed audit outputs into inference or fit."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import numpy as np
from common import ROOT

sys.path.insert(0, str(ROOT / "tools"))
from convergence import records, study, solve, deck
from storage_validation import fixed
from city_audit import partition
from city_map import arrays
from city_rain import branches
from control_wave import compare, engine

OUT = ROOT / "reports/adaptive"
CACHE = ROOT / ".run/cv"
STEPS = (0.5, 0.25, 0.125)


def convergence(store=False):
    cases = sorted((ROOT / ".run/convergence").glob("*.json"))
    if not cases:
        raise RuntimeError("Run tools/convergence.py first")
    raw = [dict(site=records()[0][int(p.stem)]["id"], runs=json.loads(p.read_bytes())) for p in cases]
    assert len(raw) == 11 and all(set(r["runs"]) == set(raw[0]["runs"]) for r in raw)
    summary = {}
    for key in raw[0]["runs"]:
        a = np.array([abs(r["runs"][key]["error"]) for r in raw])
        summary[key] = dict(passed=int((a < 0.1).sum()), mean=float(a.mean()), maximum=float(a.max()))
    out = dict(source="Unaltered SWMM 5.2.4", thresholdPercent=0.1, cases=raw, summary=summary)
    print("Original solver checks", summary, flush=True)
    (OUT if store else CACHE).joinpath("convergence.json").write_text(
        json.dumps(out, indent=2) + "\n", encoding="utf8"
    )


def diverges(x, y):
    return abs(x - y) > max(5.0, 0.2 * max(x, y))


def local_case(i, test):
    row = records()[0][i]
    w, n = study(i)
    stock = solve(deck(n, w[0])[0], engine(test))
    results = [compare(w[0], n, step=dt, test=test) for dt in STEPS]
    v = [r["sampled2s"] for r in results]
    return dict(
        site=row["id"],
        index=i,
        stockReported=row["wave"],
        stockError=row["error"],
        stockReplay=stock[0],
        stockWarnings=stock[2],
        quick=row["approximate"],
        stockDifference=abs(stock[0] - row["error"]),
        changed=diverges(row["wave"], v[0]),
        refined=diverges(v[0], v[-1]),
        deltaM3=abs(v[0] - v[-1]),
        samples=results,
    )


def work(opt):
    if opt.job == "district":
        parts = partition(opt.workers)[opt.shard]
        w = fixed(False)
        n = branches(arrays("drain"), *w)
    else:
        parts = list(range(25))[opt.shard :: opt.workers]
    with (CACHE / f"{opt.job}-{opt.shard}.jsonl").open("w") as f:
        for j, group in enumerate(parts):
            if opt.job == "district":
                attempts = []
                dt = opt.step
                while True:
                    try:
                        item = compare(w[0], n, components=group, step=dt, test=opt.test)
                    except RuntimeError as e:
                        if "TIDE CV 500/11" not in str(e) or dt <= 0.0625:
                            raise
                        attempts.append(dict(step=dt, rejected="sealed internal vertex overflow"))
                    else:
                        if item["maxPredictorGapM"] <= 0.1 or dt <= 0.0625:
                            break
                        attempts.append(dict(step=dt, gap=item["maxPredictorGapM"], volume=item["volume"]))
                    dt *= 0.5
                item["priorAttempts"] = attempts
                item["label"] = int(min(group))
            else:
                item = local_case(group, opt.test)
            f.write(json.dumps(item, allow_nan=False) + "\n")
            f.flush()
            if opt.job == "local" or not j % 30:
                print("CV", opt.shard, j + 1, len(parts), flush=True)


def summarize(a):
    v = sum(r["inflow"] for r in a)
    trials = sum(r["nodeSteps"] for r in a)
    grade = dict(
        segments=sum(r["segments"] for r in a),
        groups=sum(r["groups"] for r in a),
        batches=len(a),
        passed=sum(r["ok"] for r in a),
        step=a[0]["step"] if len({q["step"] for q in a}) == 1 else "adaptive",
        maxAbsolute=max(abs(r["error"]) for r in a),
        weightedAbsolute=sum(abs(r["error"]) * r["inflow"] for r in a) / v,
        maxResidualPct=max(r["maxResidualPct"] for r in a),
        maxResidualM3=max(r["maxResidualM3"] for r in a),
        maxPredictorGapM=max(r["maxPredictorGapM"] for r in a),
        predictorGapFraction=sum(r["aboveTolerance"] for r in a) / trials,
        limitedFraction=sum(r["limited"] for r in a) / trials,
        untransportedTrialM3=sum(r["untransportedTrialM3"] for r in a),
        warnings=sum(r["warnings"] for r in a),
        inflow=v,
        volume=sum(r["volume"] for r in a),
        sampled2s=sum(r["sampled2s"] for r in a),
        independentResidualM3=sum(
            r["initial"] + r["inflow"] - r["volume"] - r["outlet"] - r["final"] for r in a
        ),
    )
    return grade


def main(opt):
    CACHE.mkdir(parents=True, exist_ok=True)
    if opt.job == "convergence":
        return convergence(opt.reference)
    if opt.shard is not None:
        return work(opt)
    t = time.monotonic()

    def task(i):
        cmd = [
            sys.executable,
            "-I",
            "-B",
            "-X",
            "utf8",
            "-u",
            str(Path(__file__)),
            "--workers",
            str(opt.workers),
            "--job",
            opt.job,
            "--shard",
            str(i),
            "--step",
            str(opt.step),
        ]
        if opt.test:
            cmd.append("--test")
        subprocess.run(cmd, cwd=ROOT, check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    with ThreadPoolExecutor(opt.workers) as pool:
        list(pool.map(task, range(opt.workers)))
    a = [
        json.loads(line)
        for i in range(opt.workers)
        for line in (CACHE / f"{opt.job}-{i}.jsonl").read_bytes().splitlines()
    ]
    path = ROOT / (".work/tide_cv.dll" if opt.test else "runtime/native/tide_cv.dll")
    out = dict(
        scope="TIDE CV research, EPA SWMM v5.2.4 momentum + new volume integration. Not stock SWMM.",
        elapsed=round(time.monotonic() - t, 2),
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
    )
    if opt.job == "local":
        a.sort(key=lambda x: x["index"])
        assert [r["index"] for r in a] == list(range(25))
        out.update(
            changed=sum(r["changed"] for r in a),
            refined=sum(r["refined"] for r in a),
            maxStockDifference=max(r["stockDifference"] for r in a),
            refinedL1M3=sum(r["deltaM3"] for r in a),
            refinedMaxM3=max(r["deltaM3"] for r in a),
            summary=[summarize([r["samples"][i] for r in a]) for i in range(len(STEPS))],
        )
    else:
        a.sort(key=lambda x: x["label"])
        s = summarize(a)
        assert len({r["label"] for r in a}) == 694 and s["segments"] == 135248 and s["groups"] == 16918
        out["summary"] = s
        out["steps"] = {str(v): sum(q["step"] == v for q in a) for v in (*STEPS, 0.0625)}
    print(json.dumps(out, indent=2), flush=True)
    dest = OUT if opt.reference else CACHE
    suffix = "" if opt.job != "district" or opt.step == 0.5 else "-" + str(opt.step)
    (dest / f"cv-{opt.job}{suffix}.json").write_text(
        json.dumps(dict(out, rows=a), allow_nan=False, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--job", choices=["local", "district", "convergence"], required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--shard", type=int)
    parser.add_argument("--step", type=float, choices=STEPS, default=0.5)
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--reference", action="store_true")
    main(parser.parse_args())
