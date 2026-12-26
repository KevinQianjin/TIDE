"""Paired sparse-device ablation. A *world* is the resampling unit.
All arms get the same measurements per (installation, site, visit index).
The scorer alone has labels. A queue of 24 visits, plus explicitly charged
follow-up visits, is available to every method. Every case is retained.
"""

import argparse
import gzip
import hashlib
import json
import sys
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from common import ROOT

sys.path.insert(0, str(ROOT / "tools"))
from sparse_library import SPLITS, read, example
from city_plant import District
from sparse_plant import FieldDriver
from sparse_observer import Sparse, VISIT_BASE, FIELD_LIMIT
from hydraulic_rank import COVERAGES, OUTAGES

MODES = ("supply", "drain")
METHODS = ("graph", "gnn", "residual", "random")
DEST = ROOT / "reports/adaptive"
TEMP = ROOT / ".run/ablation"
REPS = 4096


def fingerprint():
    sources = [
        "app/" + x + ".py"
        for x in "sparse_observer sparse_plant telemetry field_plant hydraulic_rank pressure_search local_hydraulics graph_ops storage_wave route_value adaptive_meter city_plant city_map city_meter city_water city_rain bbx/belief".split()
    ]
    sources += ["native/hydraulic.c", "runtime/native/hydraulic.dll", "tools/sparse_library.py"]
    sources += [
        p.relative_to(ROOT).as_posix()
        for p in sorted((ROOT / "data/adaptive").glob("*.npz"))
        if p.name != "policy.npz"
    ]
    return {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in sources}


def run(d, method):
    a = Sparse(d.mode, method, compact=True)
    first24 = None
    while a.pending is not None:
        packet = d.read(a.pending["site"])
        if not a.history:
            remote = hashlib.sha256(packet.tobytes()).hexdigest()
        rep = a.accept(packet)
        if len(a.history) == VISIT_BASE + 1:
            first24 = list(a.points)
    assert first24 is not None and rep["visits"] <= FIELD_LIMIT - 1
    assert rep["status"] in ("uncertain", "partial") and rep["confidence"] is None
    assert all(i in d.count and d.count[i] <= 3 for i in rep["points"])
    assert (
        rep["unknown"] > 0 and rep["scope"]["zones"] == rep["scope"]["activeZones"] + rep["unseenZones"]
    )
    return dict(
        remote=remote,
        first=a.first,
        top=a.initial_top.tolist(),
        at24=first24,
        points=rep["points"],
        checks=[h["site"] for h in a.history[1:]],
        visits=rep["visits"],
        km=rep["fleet"]["km"],
        minutes=rep["fleet"]["elapsed"],
        cost=rep["cost"],
        unseen=rep["unseenZones"],
        unknown=rep["unknown"],
        adjoint=rep["adjoint"],
        status=rep["status"],
        delayed=rep["scope"]["delayed"],
    )


def score(row, labels):
    gold = set(labels)
    out = {k: v for k, v in row.items() if k != "top"}
    p = set(row["points"])
    out.update(
        top24=len(gold.intersection(row["top"][:24])),
        top96=len(gold.intersection(row["top"])),
        tp24=len(gold.intersection(row["at24"])),
        fp24=len(set(row["at24"]) - gold),
        tp=len(p & gold),
        fp=len(p - gold),
        miss=len(gold - p),
        match=int(bool(gold) and gold == p),
        costToFirst24=(row["first"] if row["first"] and row["first"] <= 24 else 25),
    )
    return out


def world(mode, j, split="holdout", small=False):
    levels, coords, band, seed = example(mode, split, j)
    bundle = read(mode, split, j)
    truth = np.flatnonzero(levels).tolist()
    assert int(bundle["seed"]) == seed and np.array_equal(bundle["ids"], truth)
    assert json.loads(str(bundle["grade"]))["ok"]
    signal = bundle["signal"]
    digest = hashlib.sha256(signal.tobytes()).hexdigest()
    assert digest == json.loads((DEST / f"{mode}-{split}-physics.json").read_text())["rows"][j]["signal"]
    p = District(mode, levels, np.full(len(levels) if mode == "drain" else 1, band), coords, seed=seed)
    for c in (10,) if small else COVERAGES:
        for o in (20,) if small else OUTAGES:
            start = time.perf_counter()
            # Independent instrumentation seed family. Fixed deployment, random outages.
            key = 6193709008 + int(mode == "drain") * 10000000 + 10000 * j + c * 100 + o
            results = {}
            for method in METHODS:
                d = FieldDriver(p, c, o, key, signal)
                if method == "gnn" and not results["graph"]["adjoint"]:
                    results[method] = dict(results["graph"])
                else:
                    results[method] = score(run(d, method), truth)
            assert len({r["remote"] for r in results.values()}) == 1
            yield dict(
                mode=mode,
                j=j,
                coverage=c,
                offline=o,
                installed=d.installed,
                online=d.online,
                n=len(truth),
                truth=truth,
                severity=levels[truth].astype(int).tolist(),
                methods=results,
                seconds=round(time.perf_counter() - start, 4),
            )


def worker(opt):
    files = [(mode, j) for j in range(SPLITS["holdout"][1]) for mode in MODES]
    for mode, j in files[opt.worker :: opt.workers]:
        p = TEMP / f"{mode}-{j}.json"
        if opt.resume and p.is_file() and json.loads(p.read_text())["stamp"] == opt.stamp:
            continue
        rows = list(world(mode, j))
        t = p.with_suffix(".tmp")
        t.write_text(json.dumps(dict(stamp=opt.stamp, rows=rows), allow_nan=False), encoding="ascii")
        t.replace(p)
        print(mode, j, round(sum(r["seconds"] for r in rows), 1), "s", flush=True)


def frac(a, b):
    return round(float(a / b), 7) if b else None


def ci(a, b, weights):
    hits = weights @ a
    n = weights @ b
    if not np.any(n > 0):
        return None
    return np.quantile(hits[n > 0] / n[n > 0], [0.025, 0.975]).round(7).tolist()


def summary(rows):
    # Every group uses exactly 64 independent worlds, each appearing an
    # equal number of times. Never treat masks of the same world as distinct.
    m = 64
    j = np.array([r["j"] for r in rows])
    assert len(rows) % m == 0 and (np.bincount(j) == len(rows) // m).all()
    rng = np.random.default_rng(9141093)
    weights = rng.multinomial(m, np.full(m, 1 / m), size=REPS)

    def totals(values):
        return np.bincount(j, weights=values, minlength=m)

    n = totals([r["n"] for r in rows])
    affected = totals([r["n"] > 0 for r in rows])
    clear = int(len(rows) - affected.sum())
    label = int(n.sum())
    out = dict(
        worlds=m,
        configurations=len(rows),
        positiveSets=int(affected.sum()),
        unaffected=clear,
        totalFaultInstances=label,
        methods={},
        comparisons={},
    )
    paired = {}
    for name in METHODS:
        a = [r["methods"][name] for r in rows]

        def vector(k):
            return totals([x[k] for x in a])

        def total(k):
            return int(vector(k).sum())

        def avg(k):
            return round(float(vector(k).sum() / len(rows)), 5)

        found, wrong, match = total("tp"), total("fp"), total("match")
        paired[name] = vector("tp24")
        count_fp_none = sum(r["n"] == 0 and x["fp"] > 0 for r, x in zip(rows, a))
        out["methods"][name] = dict(
            confirmedTrue=found,
            confirmedFalse=wrong,
            missed=total("miss"),
            falseOnEmpty=count_fp_none,
            precision=frac(found, found + wrong),
            recall=frac(found, label),
            recallCI=ci(vector("tp"), n, weights),
            siteRecallAt24=frac(total("tp24"), label),
            falseAt24=total("fp24"),
            recallAt24CI=ci(paired[name], n, weights),
            rankRecallAt24=frac(total("top24"), label),
            rankRecallAt96=frac(total("top96"), label),
            setsMatched=match,
            positiveSetRecovery=frac(match, affected.sum()),
            positiveSetCI=ci(vector("match"), affected, weights),
            certifiedWholeSets=0,
            partial=sum(x["status"] == "partial" for x in a),
            uncertain=sum(x["status"] == "uncertain" for x in a),
            visits=avg("visits"),
            km=avg("km"),
            elapsedMinutes=avg("minutes"),
            cost=avg("cost"),
            averageUnseenZones=avg("unseen"),
            averageUnknown=avg("unknown"),
            meanFirstOr25=avg("costToFirst24"),
        )
    for method in METHODS[1:]:
        gap = paired["graph"] - paired[method]
        out["comparisons"][method] = dict(
            recallAt24Delta=frac(gap.sum(), label), pairedCI=ci(gap, n, weights)
        )
    return out


def aggregate(rows):
    assert len(rows) == 2048
    assert len({(r["mode"], r["j"], r["coverage"], r["offline"]) for r in rows}) == 2048
    out = {}
    for mode in MODES:
        pool = [r for r in rows if r["mode"] == mode]
        out[mode] = dict(overall=summary(pool), coverage={}, configuration={})
        for c in COVERAGES:
            part = [r for r in pool if r["coverage"] == c]
            out[mode]["coverage"][str(c)] = summary(part)
            for o in OUTAGES:
                out[mode]["configuration"][f"{c}/{o}"] = summary([r for r in part if r["offline"] == o])
    return out


def main(opt):
    if opt.smoke:
        for mode in MODES:
            sample = next(world(mode, 3, "validation", True))
            print(
                mode,
                sample["seconds"],
                [(k, v["tp"], v["visits"]) for k, v in sample["methods"].items()],
                flush=True,
            )
        return
    if opt.worker is not None:
        return worker(opt)
    TEMP.mkdir(parents=True, exist_ok=True)
    sources = fingerprint()
    stamp = hashlib.sha256(json.dumps(sources, sort_keys=True).encode()).hexdigest()

    def launch(i):
        subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-X",
                "utf8",
                "-u",
                __file__,
                "--worker",
                str(i),
                "--workers",
                str(opt.workers),
                "--stamp",
                stamp,
            ]
            + (["--resume"] if opt.resume else []),
            check=True,
            cwd=ROOT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    with ThreadPoolExecutor(opt.workers) as t:
        list(t.map(launch, range(opt.workers)))
    rows = []
    for mode in MODES:
        for j in range(64):
            bundle = json.loads((TEMP / f"{mode}-{j}.json").read_text(encoding="ascii"))
            assert bundle["stamp"] == stamp
            rows.extend(bundle["rows"])
    assert sources == fingerprint()
    report = dict(
        version=4,
        experiment="paired sparse instrument simulation",
        worlds=128,
        configs=2048,
        clusterBootstrap=REPS,
        unit="world within system",
        sources=sources,
        metrics=aggregate(rows),
    )
    dest = DEST if opt.reference else TEMP
    raw = b"".join(json.dumps(r, separators=(",", ":"), allow_nan=False).encode() + b"\n" for r in rows)
    (dest / "sparse.jsonl.gz").write_bytes(gzip.compress(raw, mtime=0))
    report["uncompressedSHA256"] = hashlib.sha256(raw).hexdigest()
    (dest / "sparse.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="ascii"
    )
    for mode in MODES:
        print(mode, report["metrics"][mode]["overall"]["methods"]["graph"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--worker", type=int)
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--stamp")
    p.add_argument("--smoke", action="store_true")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--reference", action="store_true")
    main(p.parse_args())
