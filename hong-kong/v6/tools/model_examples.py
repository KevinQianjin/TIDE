"""Create training and validation episodes from the synthetic field instrument.

No stage reads challenge logs, holdout worlds, user inputs or score reports.
The labels live outside both the observer tree and the release archive.
"""

from pathlib import Path
import argparse
import concurrent.futures
import json
import subprocess
import sys
import time
import numpy as np
from common import ROOT, DATA
from city_map import arrays, catalogue
from model_instrument import field_packet
from model_field import unpack_field
from challenge_sensor import JudgeDevice, stations
from city_plant import District
from selection import Selector
from receipts import digest, require

STUDY = ROOT / ".work" / "selection-train"
SPLIT = {"train": (89772145, 384), "validation": (98371631, 96)}
COVERAGE = (2, 5, 10, 15, 20, 25, 37, 45, 50, 60, 75, 88, 95, 99)
MODES = ("supply", "drain")


def filename(mode, split, j):
    return STUDY / mode / (split + "-" + str(j) + ".npz")


def create(mode, split, j, eligible):
    seed = SPLIT[split][0]
    rng = np.random.default_rng([seed, MODES.index(mode), j])
    salt = digest(f"TIDE-train-field/{seed}/{mode}/{j}")
    data = arrays(mode)
    pairs = arrays(mode + "_survey")["pairs"]
    n = len(data["a"])
    pct = COVERAGE[(j * 3 + j // len(COVERAGE)) % len(COVERAGE)]
    noise = int(rng.choice([100, 100, 100, 150, 200]))
    live = stations(salt, len(pairs), pct)
    if j % 7 == 0:
        xy = data["mid"][pairs[:, 0]]
        key = xy @ rng.normal(size=2) + rng.normal(0, 460, len(pairs))
        live = np.sort(np.argsort(key, kind="stable")[: len(live)])
    enabled = np.zeros(n, bool)
    members = pairs[live].ravel()
    enabled[members[members >= 0]] = True
    station = np.zeros(n, dtype="i4")
    for side in pairs.T:
        valid = side >= 0
        station[side[valid]] = np.flatnonzero(valid)
    # Forecast how a residual looks after strong *measured* sites have
    # been accounted for. This training distribution is intentionally
    # enriched for missing locations. It never becomes a probability prior.
    available = eligible[~enabled[eligible]]
    count = int(rng.choice([16, 32, 64, 96, 96, 96]))
    ids = np.sort(rng.choice(available, count, replace=False))
    level = np.zeros(n)
    level[ids] = rng.integers(1, 101, size=count)
    level[ids[0]] = int(rng.integers(1, 5))
    env = np.full(n if mode == "drain" else 1, 100.0)
    plant = District(mode, level, env, seed=seed + j)
    dev = JudgeDevice.from_plant(plant, live, salt, noise)
    selector = Selector(mode, station)
    raw = dev.read({"site": -1, "ask": []}, 0)
    first = np.asarray(raw[-3 * len(live) :], dtype=float).reshape(-1, 3) * 0.1
    targets = selector.scan(live, first)
    packet = field_packet(dev, targets)
    obs = unpack_field(mode, targets, packet)
    require(selector.noise > 0 and np.all(enabled[obs[0]]) and not np.any(enabled[ids]))
    # Training inputs contain sensor records. The label and amplitude
    # fields are consumed exclusively by the supervised loss.
    np.savez(
        filename(mode, split, j),
        samples=np.array(packet, dtype=np.int32),
        live=np.packbits(enabled),
        sigma=selector.noise,
        ids=ids.astype("i4"),
        amp=level[ids].astype("f4"),
    )
    return int(len(ids))


def main():
    opt = argparse.ArgumentParser()
    opt.add_argument("--part", type=int)
    opt.add_argument("--workers", type=int, default=4)
    args = opt.parse_args()
    require(1 <= args.workers <= 6)
    if args.part is None:
        STUDY.mkdir(parents=True, exist_ok=True)
        for mode in MODES:
            (STUDY / mode).mkdir(exist_ok=True)
            el = np.array(
                [
                    i
                    for i, d in enumerate(catalogue(mode)["links"])
                    if d["k"] not in ("tie", "reservoir")
                ],
                dtype=np.int32,
            )
            np.save(STUDY / mode / "eligible.npy", el)
            if mode == "supply":
                np.savez_compressed(DATA / "adaptive/supply-eligible.npz", links=el)
        start = time.perf_counter()

        def launch(i):
            subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    "-X",
                    "utf8",
                    "-u",
                    str(Path(__file__).resolve()),
                    "--part",
                    str(i),
                    "--workers",
                    str(args.workers),
                ],
                cwd=ROOT,
                check=True,
            )

        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(launch, range(args.workers)))
        meta = {
            "elapsed": round(time.perf_counter() - start, 3),
            "splits": SPLIT,
            "coverage": COVERAGE,
            "inputs": {
                p: digest((ROOT / p).read_bytes())
                for p in [
                    "tools/model_examples.py",
                    "app/model_field.py",
                    "app/model_instrument.py",
                    "app/challenge_sensor.py",
                    "app/selection.py",
                    "app/field_design.py",
                    "app/drain_design.py",
                    "app/field_match.py",
                    "data/adaptive/drain-transfer.npz",
                    "data/adaptive/supply-eligible.npz",
                ]
            },
        }
        (STUDY / "generated.json").write_text(json.dumps(meta, indent=2), encoding="utf8")
        print("Generated", meta["elapsed"], "seconds")
        return
    for mode in MODES:
        el = np.load(STUDY / mode / "eligible.npy")
        for split, (_, size) in SPLIT.items():
            total = 0
            for j in range(args.part, size, args.workers):
                total += create(mode, split, j, el)
            print(mode, split, args.part, total, "labels")


if __name__ == "__main__":
    main()
