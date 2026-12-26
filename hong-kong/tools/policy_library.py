"""Offline sequential-policy simulator. Public features and private feedback
are stored separately. No labels are exposed to the decision function.
"""

import sys
import json
import argparse
import subprocess
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from common import ROOT

sys.path.insert(0, str(ROOT / "tools"))
from sparse_library import SPLITS, read, example
from city_plant import District
from sparse_plant import FieldDriver
from sparse_observer import residual_ranking, Confirmation
from hydraulic_rank import COVERAGES, decode, rank
from pressure_search import probe, fuse
from adaptive_meter import graph
from city_map import arrays

BANK = ROOT / ".run/qbank"
HORIZON = 32
STRATEGIES = ("hybrid", "residual", "unobserved", "audit")
VERSION = 2


def offers(mode, k, obs):
    i, lag, grade, signals, _ = obs
    g = graph(mode)
    y = rank(mode, obs)
    n = len(y)
    direct = residual_ranking(mode, obs)
    score = y
    if mode == "supply" and len(i) / n < 0.14:
        _, z, _ = probe(obs)
        if np.any(z > 0):
            score = fuse(y, z)
    visible = np.zeros(n, dtype=bool)
    visible[i] = True
    z = g["zone"]
    blind = (np.bincount(z[i], minlength=int(z.max() + 1)) == 0)[z]
    # All ranking, layout and tie-breaking choices below are functions
    # of delivered sensors, public topology and a protocol randomizer only.
    rng = np.random.default_rng(k)
    order = np.argsort(-score + 1e-7 * rng.random(n))
    local = np.argsort(-direct + 1e-7 * rng.random(n))
    spare = order[~visible[order]]
    audit = np.flatnonzero(blind & ~visible)
    if len(audit) < HORIZON:
        audit = np.flatnonzero(~visible)
    alternate = rng.choice(audit, HORIZON, replace=False)
    stacks = np.stack([order[:HORIZON], local[:HORIZON], spare[:HORIZON], alternate])
    sites, inv = np.unique(stacks.ravel(), return_inverse=True)
    hi = np.empty(n)
    hi[order] = 1.0 / (1.0 + np.arange(n) / 8)
    info = np.zeros((n, 2))
    info[i] = np.stack([grade, lag * 0.5], axis=1)
    features = np.column_stack(
        [
            hi[sites],
            np.tanh(0.3 * y[sites]),
            np.tanh(0.35 * direct[sites]),
            visible[sites],
            blind[sites],
            info[sites],
        ]
    )
    mid = arrays(mode + "_survey")["mid"][sites]
    return dict(
        offers=inv.reshape(stacks.shape),
        ids=sites,
        x=features,
        mid=mid,
        groups=g["group"][sites],
        online=len(i) / n,
    )


def reply(d, i):
    t = Confirmation(d.mode, i)
    for cost in range(1, 4):
        r = d.field(i)
        t.update(r[:3] * 1e-6, r[3:7] * 0.1, r[7:10] * 0.1)
        if t.status != "ambiguous":
            break
    return (int(t.status == "positive"), int(t.status == "ambiguous"), cost)


def file(mode, split, j, c):
    return BANK / f"v{VERSION}-{mode}-{split}-{j}-{c}.npz"


def build(mode, split, j):
    levels, c, b, seed = example(mode, split, j)
    r = read(mode, split, j)
    if not json.loads(str(r["grade"]))["ok"]:
        raise ArithmeticError("Unqualified scene")
    p = District(mode, levels, np.full(len(levels) if mode == "drain" else 1, b), c, seed=seed)
    for h, coverage in enumerate(COVERAGES):
        path = file(mode, split, j, coverage)
        if path.is_file():
            continue
        noise = (
            15130785800 + 1000000 * int(mode == "drain") + 10000 * list(SPLITS).index(split) + j * 10 + h
        )
        offline = (0, 10, 20, 30)[(j + h) % 4]
        d = FieldDriver(p, coverage, offline, noise, r["signal"])
        features = offers(mode, noise + 303, decode(d.survey(), mode))
        sites = features["ids"]
        # A counterfactual table of real local-solver outcomes. The offline
        # simulator reveals only the outcome of the action that was executed.
        observed = np.array([reply(d, int(i)) for i in sites], dtype="i4")
        tmp = path.with_suffix(".tmp")
        with tmp.open("wb") as stream:
            np.savez_compressed(
                stream,
                **features,
                replies=observed,
                labels=levels[sites] > 0,
                totalFaults=len(r["ids"]),
                coverage=coverage,
                offline=offline,
            )
        tmp.replace(path)


def main(opt):
    BANK.mkdir(exist_ok=True, parents=True)
    if opt.worker is not None:
        jobs = [
            (m, k, j)
            for k, (_, size) in SPLITS.items()
            for j in range(size)
            for m in ("supply", "drain")
        ]
        for i, task in enumerate(jobs[opt.worker :: opt.workers]):
            build(*task)
            if i % 8 == 0:
                print(opt.worker, i, task, flush=True)
        return

    def run(i):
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
            ],
            check=True,
            cwd=ROOT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    with ThreadPoolExecutor(opt.workers) as t:
        list(t.map(run, range(opt.workers)))
    print("ready", len(list(BANK.glob(f"v{VERSION}-*.npz"))), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--worker", type=int)
    p.add_argument("--workers", type=int, default=3)
    main(p.parse_args())
