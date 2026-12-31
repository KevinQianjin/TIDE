"""Build proposal-training episodes separate from GraphSAGE and scoring.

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
from model_instrument import field_packet
from model_field import unpack_field
from challenge_sensor import JudgeDevice, stations
from city_plant import District
from field_priority import (
    attributes,
    candidates,
    graph_rank,
    remove_supported,
    MIN_FIT,
    CROSS_LINK,
    screen,
)
from field_design import eligible
from selection import Selector
from receipts import digest, require

STUDY = ROOT / ".work" / "selection-train"
SPLITS = {
    "train": (128452903, 3200),
    "validation": (351526918, 640),
    "calibration": (870113659, 1536),
}
GRID = (1, 3, 5, 10, 15, 20, 25, 30, 37, 45, 50, 55, 60, 67, 75, 85, 90, 95, 99)
MODES = ("supply", "drain")


def sources(mode):
    names = [
        "app/model_instrument.py",
        "app/selection.py",
        "app/field_match.py",
        "app/field_design.py",
        "app/drain_design.py",
        "app/transfer_rank.py",
        "data/adaptive/drain-transfer.npz",
        "app/field_graph.py",
        "app/model_field.py",
        "tools/priority_examples.py",
        "app/challenge_sensor.py",
        f"data/adaptive/{mode}-selection.npz",
        "data/adaptive/supply-eligible.npz",
    ]
    import inspect

    includes = [remove_supported, candidates, graph_rank, attributes, screen]
    from field_priority import drain_templates, best, neighbours, ALARM

    includes.extend([drain_templates, best, neighbours])
    return {
        **{k: digest((ROOT / k).read_bytes()) for k in names},
        "proposals": digest(
            "".join(inspect.getsource(f) for f in includes) + repr((MIN_FIT, ALARM, CROSS_LINK))
        ),
    }


def synthetic(mode, split, j):
    seed = SPLITS[split][0]
    rng = np.random.default_rng([seed, MODES.index(mode), j])
    salt = digest(f"priority-v1-{mode}-{seed}-{j}")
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
    if split == "calibration":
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
    result = unpack_field(mode, targets, field_packet(dev, targets))
    route.field(result)
    return route, result, sites


def capture(mode, split, j):
    top, obs, labels = synthetic(mode, split, j)
    noise = float(np.clip(top.noise, 1.0, 2.2))
    residual = remove_supported(mode, obs, {}, noise)
    strength, fit = candidates(top, residual, ~top.live & eligible(mode), noise)
    pool = np.flatnonzero(screen(mode, fit))
    raw = graph_rank(top, residual) if len(pool) else np.zeros(top.n, dtype="f4")
    features = (
        attributes(top, residual, strength, fit, raw, pool)
        if len(pool)
        else np.empty((0, 20), dtype="f4")
    )
    require(features.shape == (len(pool), 20))
    context = np.column_stack(
        (
            top.methods[top.group[pool]],
            np.full(len(pool), top.replies / top.k),
            np.full(len(pool), top.noise),
            np.full(len(pool), top.drift or 0.0),
            np.full(len(pool), top.delay or 0.0),
            np.full(len(pool), top.quality or 0.0),
        )
    )
    # Only this line uses the synthetic answer for supervised labels.
    return features, np.isin(pool, labels), len(labels), context.astype("f4")


def worker(mode, part, workers):
    out = STUDY / ("priority-" + mode)
    for split, (_, size) in SPLITS.items():
        examples = []
        labels = []
        contexts = []
        groups = []
        tick = time.perf_counter()
        for j in range(part, size, workers):
            x, y, total, ctx = capture(mode, split, j)
            contexts.append(ctx)
            examples.append(x)
            labels.append(y)
            groups.append((j, len(y), total))
            if len(groups) % 80 == 0:
                print(
                    mode,
                    split,
                    part,
                    len(groups),
                    int(np.concatenate(labels).sum()),
                    "positives",
                    round(time.perf_counter() - tick, 1),
                    "s",
                    flush=True,
                )
        np.savez_compressed(
            out / f"{split}-{part}.npz",
            features=np.vstack(examples),
            context=np.vstack(contexts),
            label=np.concatenate(labels),
            groups=np.asarray(groups, dtype="i4"),
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=MODES)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--part", type=int)
    opt = parser.parse_args()
    require(1 <= opt.workers <= 8)
    if opt.part is not None:
        return worker(opt.mode, opt.part, opt.workers)
    out = STUDY / ("priority-" + opt.mode)
    out.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    metadata = sources(opt.mode)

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
                opt.mode,
                "--part",
                str(i),
                "--workers",
                str(opt.workers),
            ],
            cwd=ROOT,
            check=True,
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=opt.workers) as pool:
        list(pool.map(launch, range(opt.workers)))
    require(metadata == sources(opt.mode))
    manifest = dict(
        splits=SPLITS,
        grid=GRID,
        workers=opt.workers,
        dependencies=metadata,
        elapsed=round(time.perf_counter() - start, 3),
    )
    (out / "generated.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf8")
    print(opt.mode, "priority episodes", manifest["elapsed"], "seconds")


if __name__ == "__main__":
    main()
