"""Fresh hydraulic scenes reserved for transfer, plus a disjoint calibration set.
No tuning procedure may sample the transfer split.
"""

import argparse
import json
import hashlib
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from common import ROOT

sys.path.insert(0, str(ROOT / "tools"))
from city_map import arrays
from field_plant import physical
from sparse_plant import difference

PLAN = {"calibrate": (71690347313, 64), "transfer": (164920592201, 256)}
FOLDER = ROOT / ".run/transfer"
MODES = ("supply", "drain")
FAULTS = (0, 1, 1, 2, 2, 3, 4, 8, 1, 2, 3, 5, 12, 1, 3, 6)


def scenario(mode, trial, j):
    seed, count = PLAN[trial]
    if not 0 <= j < count:
        raise ValueError("Index")
    rng = np.random.default_rng([seed, j, int(mode == "drain")])
    d = arrays(mode)
    coords = d["mid"].copy()
    levels = np.zeros(len(coords))
    k = FAULTS[j % 16]
    ids = rng.choice(len(coords), k, replace=False)
    levels[ids] = rng.integers(1, 101, k)
    if j % 16 in (1, 8, 9, 10):
        levels[ids[0]] = rng.integers(1, 10)
    if (j // 4) % 2:
        coords[ids] += rng.normal(0, 65, (k, 2))
    weather = int(rng.choice([88, 100, 112]) if mode == "supply" else rng.integers(0, 221))
    return levels, coords, weather, int(rng.integers(2**50, 2**53))


def path(mode, trial, j):
    return FOLDER / f"{mode}-{trial}-{j}.npz"


def read(mode, trial, j):
    with np.load(path(mode, trial, j), allow_pickle=False) as f:
        return dict(f)


def compute(mode, trial, j):
    target = path(mode, trial, j)
    if target.exists():
        return
    t = time.perf_counter()
    levels, coords, weather, seed = scenario(mode, trial, j)
    trace, grade = physical(mode, levels, coords, weather, seed)
    signal = difference(mode, trace)
    ids = np.flatnonzero(levels)
    if not np.isfinite(signal).all():
        raise ValueError("Bad solver values")
    p = target.with_suffix(".tmp")
    with p.open("wb") as f:
        np.savez_compressed(
            f,
            ids=ids,
            signal=signal,
            seed=seed,
            band=weather,
            truth=levels[ids],
            grade=json.dumps(grade),
            seconds=time.perf_counter() - t,
        )
    p.replace(target)


def main(opt):
    FOLDER.mkdir(exist_ok=True, parents=True)
    if opt.worker is not None:
        schedule = [(m, k, j) for k, (_, n) in PLAN.items() for j in range(n) for m in MODES]
        for idx, task in enumerate(schedule[opt.worker :: opt.workers]):
            compute(*task)
            if not idx % 16:
                print(opt.worker, task, flush=True)
        return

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
                "--worker",
                str(j),
                "--workers",
                str(opt.workers),
            ],
            cwd=ROOT,
            check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    with ThreadPoolExecutor(opt.workers) as pool:
        list(pool.map(launch, range(opt.workers)))
    known = set()
    results = {}
    for trial, (seed, n) in PLAN.items():
        for mode in MODES:
            reports = []
            for j in range(n):
                row = read(mode, trial, j)
                grading = json.loads(str(row["grade"]))
                key = int(row["seed"])
                assert key not in known
                known.add(key)
                reports.append(
                    dict(
                        j=j,
                        seed=key,
                        n=len(row["ids"]),
                        ok=grading["ok"],
                        worst=grading["maxError"],
                        sha=hashlib.sha256(row["signal"].tobytes()).hexdigest(),
                    )
                )
            results[f"{mode}-{trial}"] = dict(
                master=seed, worlds=n, accepted=sum(r["ok"] for r in reports), rows=reports
            )
            print(
                mode,
                trial,
                n,
                sum(r["ok"] for r in reports),
                max(r["worst"] for r in reports),
                flush=True,
            )
    folder = ROOT / "reports/adaptive" if opt.reference else FOLDER
    (folder / "transfer-physics.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--worker", type=int)
    p.add_argument("--reference", action="store_true")
    main(p.parse_args())
