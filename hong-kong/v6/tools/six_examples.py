"""Build independent excitation and graph-attention episodes separate from GraphSAGE and scoring.

Labels are generated for offline optimisation only. Standard traffic never
writes a training record. The detector can receive only a panel of actual
respondents. Candidate features do not contain site IDs, salts or targets.
"""

from pathlib import Path
import argparse
import concurrent.futures
import json
import subprocess
import sys
import time
import numpy as np
from common import ROOT
from city_map import arrays

from six_instrument import active_packet
from six_field import panel
from six_features import Proposals
from model_field import unpack_field
from challenge_sensor import JudgeDevice, stations
from city_plant import District
from field_design import eligible
from selection import Selector
from receipts import digest, require

BASE = ROOT / ".work" / "six-train"
SPLITS = {
    "pilot": (75742583, 256),
    "train": (129120041, 4096),
    "validation": (160263337, 768),
    "calibration": (3741071537, 1536),
}
GRID = (1, 3, 5, 10, 15, 20, 25, 30, 37, 45, 50, 55, 60, 67, 75, 85, 90, 95, 99)
MODES = ("supply", "drain")


def synthetic(mode, split, j):
    seed = SPLITS[split][0]
    rng = np.random.default_rng([seed, MODES.index(mode), j])
    salt = digest(f"tomography-6-{mode}-{seed}-{j}")
    pct = int(rng.choice(GRID))
    noise = int(rng.choice([100, 100, 150, 200]))
    data = arrays(mode)
    pairs = arrays(mode + "_survey")["pairs"]
    responded = stations(salt, len(pairs), pct)
    if j % 5 == 3:
        mid = data["mid"][pairs[:, 0]]
        proj = mid @ rng.normal(size=2) + rng.normal(0, 230, len(mid))
        responded = np.sort(np.argsort(proj, kind="stable")[: len(responded)])
    n = len(data["a"])
    station = np.zeros(n, dtype="i4")
    for col in pairs.T:
        ok = col >= 0
        station[col[ok]] = np.flatnonzero(ok)
    enabled = np.zeros(len(pairs), bool)
    enabled[responded] = True
    # Simulate a residual after known, directly measured contributions have
    # been removed. No censoring by signal strength or sensor quality.
    options = np.flatnonzero(eligible(mode) & ~enabled[station])
    count = int(
        rng.choice(
            [0, 1, 2, 3, 4, 6, 8, 12, 16, 24] if split == "train" else [0, 1, 2, 3, 4, 6, 9, 12]
        )
    )
    if split in ("calibration", "pilot"):
        # A separate set for fitting acquisition policies. Draw incidents on
        # the whole network, then keep the withheld sites of the residual.
        # This independent distribution is not an input to online inference.
        population = int(rng.integers(0, 18))
        count = int(
            rng.hypergeometric(len(options), int(eligible(mode).sum()) - len(options), population)
        )
    sites = rng.choice(options, count, replace=False)
    level = np.zeros(n)
    level[sites] = rng.integers(1, 101, count)
    if count and j % 4 == 2:
        level[sites[0]] = int(rng.integers(1, 6))
    env = np.full(n if mode == "drain" else 1, float(rng.integers(30, 160)))
    plant = District(mode, level, env, seed=j + seed)
    dev = JudgeDevice.from_plant(plant, responded, salt, noise)
    route = Selector(mode, station)
    packet = dev.read({"site": -1, "ask": []}, 0)
    y = np.array(packet[-3 * len(responded) :], float).reshape(-1, 3) * 0.1
    targets = route.scan(responded, y)
    if mode == "drain":
        targets = panel(route.live, route.z, len(targets))
    result = unpack_field(mode, targets, active_packet(dev, targets))
    route.field(result)
    return route, result, sites


def example(mode, split, j):
    route, obs, labels = synthetic(mode, split, j)
    proposal = Proposals(route, obs)
    sites, x, nodes = proposal.collect({}, set())
    layer = np.isin(sites, labels)
    stats = [
        j,
        len(sites),
        len(labels),
        int(layer.sum()),
        int(np.sum(proposal.info[labels] >= 4.75)),
        proposal.screened,
        route.replies,
    ]
    return x, nodes, layer, stats


def sources(mode):
    return {
        f: digest((ROOT / f).read_bytes())
        for f in (
            "app/six_features.py",
            "app/six_match.py",
            "app/six_field.py",
            "app/six_instrument.py",
            "tools/six_examples.py",
            "app/selection.py",
            "app/field_graph.py",
            "app/field_design.py",
            "app/field_match.py",
            "app/field_priority.py",
            "app/model_field.py",
            "app/hydraulic_rank.py",
            "app/graph_ops.py",
            "app/challenge_sensor.py",
            "app/city_plant.py",
            "app/fused_rank.py",
            "app/expert_policy.py",
            "app/inverse_flow.py",
            "data/adaptive/water-operator.npz",
            "data/autonomy/drain-witness.npz",
            "data/autonomy/drain-test.npz",
            f"data/adaptive/{mode}-selection.npz",
            f"data/adaptive/{mode}-priority.npz",
            f"data/adaptive/{mode}-policy.npz",
            f"data/city/{mode}.npz",
            f"data/city/{mode}_survey.npz",
        )
    }


def produce(mode, split, wid, workers):
    start = time.perf_counter()
    folder = BASE / mode
    folder.mkdir(exist_ok=True, parents=True)
    end = SPLITS[split][1]
    seq = range(wid, end, workers)
    scenes = []
    for j in seq:
        item = example(mode, split, j)
        scenes.append(item)
        if wid == 0 and len(scenes) % 32 == 0:
            print(mode, split, j, "of", end, round(time.perf_counter() - start, 1), flush=True)
    x, edges, label, stats = zip(*scenes, strict=True)
    np.savez_compressed(
        folder / f"{split}-{wid}.npz",
        features=np.concatenate(x),
        nodes=np.concatenate(edges),
        labels=np.concatenate(label),
        stats=np.asarray(stats, dtype="i4"),
    )


def main():
    arg = argparse.ArgumentParser()
    arg.add_argument("--mode", required=True, choices=MODES)
    arg.add_argument("--split", required=True, choices=tuple(SPLITS))
    arg.add_argument("--workers", type=int, default=7)
    arg.add_argument("--part", type=int)
    opt = arg.parse_args()
    require(1 <= opt.workers <= 10)
    if opt.part is not None:
        require(0 <= opt.part < opt.workers)
        return produce(opt.mode, opt.split, opt.part, opt.workers)
    clock = time.perf_counter()
    hashes = sources(opt.mode)

    def job(i):
        subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-X",
                "utf8",
                "-u",
                str(Path(__file__).resolve()),
                "--mode",
                opt.mode,
                "--split",
                opt.split,
                "--workers",
                str(opt.workers),
                "--part",
                str(i),
            ],
            cwd=ROOT,
            check=True,
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=opt.workers) as pool:
        list(pool.map(job, range(opt.workers)))
    require(hashes == sources(opt.mode), "Inputs changed during generation")
    folder = BASE / opt.mode
    files = {}
    total = []
    for i in range(opt.workers):
        file = folder / f"{opt.split}-{i}.npz"
        files[file.name] = digest(file.read_bytes())
        with np.load(file, allow_pickle=False) as data:
            total.append(data["stats"])
    stats = np.concatenate(total)
    require(sorted(stats[:, 0]) == list(range(SPLITS[opt.split][1])))
    totals = stats.sum(axis=0)
    result = dict(
        mode=opt.mode,
        split=opt.split,
        seed=SPLITS[opt.split][0],
        scenes=len(stats),
        candidates=int(totals[1]),
        faults=int(totals[2]),
        retained=int(totals[3]),
        weights=files,
        sources=hashes,
        workers=opt.workers,
    )
    (folder / f"{opt.split}.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print(opt.mode, opt.split, totals.tolist(), "seconds", round(time.perf_counter() - clock, 1))


if __name__ == "__main__":
    main()
