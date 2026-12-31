"""Generate solver traces on disjoint seed streams. Only differential
measurements pass through a sensor encoder. Labels are scorer/trainer only.
"""

import sys
import subprocess
import hashlib
import json
import argparse
import time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from common import ROOT

sys.path.insert(0, str(ROOT / "tools"))
from city_map import arrays
from field_plant import physical
from sparse_plant import difference

DATASET = ROOT / ".run/telemetry"
SPLITS = {"fit": (17326151, 96), "validation": (79105141, 16), "holdout": (341590073, 64)}


def example(mode, split, j):
    d = arrays(mode)
    seed, count = SPLITS[split]
    assert 0 <= j < count
    rng = np.random.default_rng([seed, j, int(mode == "drain")])
    n = len(d["a"])
    if split == "fit":
        k = (32, 64, 96, 96)[j % 4]
    elif split == "validation":
        k = (1, 3, 8, 32)[j % 4]
    else:
        k = (0, 1, 1, 2, 2, 3, 4, 8, 1, 2, 3, 5, 12, 1, 3, 6)[j % 16]
    ids = rng.choice(n, k, replace=False)
    levels = np.zeros(n)
    levels[ids] = rng.integers(1, 101, k)
    if split == "holdout" and j % 16 in (1, 8, 9, 10):
        levels[ids[0]] = rng.integers(1, 10)
    coords = d["mid"].copy()
    if (j // 4) % 2:
        coords[ids] += rng.normal(0, 65, (k, 2))
    band = int(rng.choice([88, 100, 112])) if mode == "supply" else int(rng.integers(0, 221))
    return levels, coords, band, int(rng.integers(10**14, 10**15))


def file(mode, split, j):
    return DATASET / f"{mode}-{split}-{j}.npz"


def generate(mode, split, j):
    start = time.perf_counter()
    levels, coords, band, seed = example(mode, split, j)
    trace, grade = physical(mode, levels, coords, band, seed)
    signal = difference(mode, trace)
    assert signal.shape == (3, len(levels), 2)
    assert np.isfinite(signal).all()
    ids = np.flatnonzero(levels)
    dest = file(mode, split, j)
    temp = dest.with_suffix(".tmp")
    with temp.open("wb") as stream:
        np.savez_compressed(
            stream,
            signal=signal,
            ids=ids,
            truth=levels[ids],
            coordinates=coords[ids],
            band=band,
            seed=seed,
            grade=json.dumps(grade),
            seconds=time.perf_counter() - start,
        )
    temp.replace(dest)


def read(mode, split, j):
    with np.load(file(mode, split, j), allow_pickle=False) as f:
        return dict(f)


def work(opt):
    for j in range(opt.worker, SPLITS[opt.split][1], opt.workers):
        if not (opt.resume and file(opt.mode, opt.split, j).exists()):
            generate(opt.mode, opt.split, j)
        if not ((j // opt.workers) % 6):
            print(opt.mode, opt.split, j, flush=True)


def main(opt):
    DATASET.mkdir(exist_ok=True)
    if opt.worker is not None:
        return work(opt)

    def run(j):
        subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-X",
                "utf8",
                "-u",
                __file__,
                "--mode",
                opt.mode,
                "--split",
                opt.split,
                "--workers",
                str(opt.workers),
                "--worker",
                str(j),
            ]
            + (["--resume"] if opt.resume else []),
            check=True,
            cwd=ROOT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    with ThreadPoolExecutor(opt.workers) as pool:
        list(pool.map(run, range(opt.workers)))
    manifest = []
    for j in range(SPLITS[opt.split][1]):
        r = read(opt.mode, opt.split, j)
        g = json.loads(str(r["grade"]))
        manifest.append(
            dict(
                j=j,
                seed=int(r["seed"]),
                n=len(r["ids"]),
                maxError=g["maxError"],
                ok=g["ok"],
                seconds=round(float(r["seconds"]), 4),
                signal=hashlib.sha256(r["signal"].tobytes()).hexdigest(),
            )
        )
    info = dict(
        split=opt.split,
        mode=opt.mode,
        count=len(manifest),
        valid=sum(r["ok"] for r in manifest),
        maxError=max(r["maxError"] for r in manifest),
        seed=SPLITS[opt.split][0],
        rows=manifest,
    )
    out = ROOT / "reports/adaptive" if opt.reference else DATASET
    (out / (opt.mode + "-" + opt.split + "-physics.json")).write_text(
        json.dumps(info, indent=2) + "\n", encoding="utf8"
    )
    print({k: v for k, v in info.items() if k != "rows"}, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["supply", "drain"], required=True)
    p.add_argument("--split", choices=list(SPLITS), required=True)
    p.add_argument("--reference", action="store_true")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--worker", type=int, default=None)
    p.add_argument("--workers", type=int, default=2)
    main(p.parse_args())
