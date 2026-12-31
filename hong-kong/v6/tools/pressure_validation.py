"""Validate endpoint energies & acquisition ranks without the transfer split."""

import sys
import json
import argparse
import time
from common import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import numpy as np
from transfer_set import read, PLAN
from inverse_flow import Operator
from pressure_search import fuse, probe
from hydraulic_rank import rank, decode
from telemetry import install, observe


def inputs(r, c, j):
    ids, _ = install("supply", c, 20, 11907011 + j)
    return decode(observe("supply", r["signal"], np.asarray([r["band"]]), ids, 11510983 + j), "supply")


def validate(op):
    rng = np.random.default_rng(43172831)
    i = np.r_[rng.choice(op.m, 256, False), rng.choice(op.ids, 256, False)]
    e = []
    err = 0.0
    for sel in np.array_split(i, 32):
        x = op.columns(sel, 1.0)
        y = op.columns(sel, 0.0)
        truth = np.stack([np.sum(t, axis=(0, 1)) for t in (x * x, x * y, y * y)], axis=1)
        e.extend(((truth - op.energy[sel]) / np.maximum(0.1, np.abs(truth))).ravel())
        y0 = rng.normal(size=x.shape[:2])
        a, b = op.back(y0)
        for z, col in ((x, a), (y, b)):
            direct = np.einsum("ijk,ij->k", z, y0)
            err = max(
                err, float(np.max(np.abs(direct - col[sel])) / np.linalg.norm(z) / np.linalg.norm(y0))
            )
    assert max(np.abs(e)) < 1e-5 and err < 1e-10
    return dict(columns=len(i) * 2, maxScaledDiscrepancy=float(max(np.abs(e))), adjointError=err)


def candidates(g, h):
    peak = h["normalized"]
    x = h["explained"]
    return {
        "max": peak,
        "mix": peak + 0.012 * g.clip(-6, 6),
        "mixSmall": peak + 0.004 * g.clip(-6, 6),
        "contact": peak + 0.001 * np.log1p(x),
        "strong": peak + 0.035 * g.clip(-6, 6),
        "select": peak + 0.012 * g.clip(-6, 6) + 0.002 * np.log1p(x),
        "stable": peak + 0.005 * np.tanh(g) + 0.001 * np.log1p(x),
        "soft": peak + 0.025 * np.tanh(g) + 0.003 * np.log1p(x),
    }


def run(reference):
    metrics = {}
    start = time.perf_counter()
    tests = None
    for c in (10, 5, 20, 50):
        rows = []
        for j in range(PLAN["calibrate"][1]):
            r = read("supply", "calibrate", j)
            obs = inputs(r, c, j)
            g = rank("supply", obs)
            base = fuse(g, probe(obs)[1]) if c < 20 else g
            scores = dict(graph=g, previous=base)
            for rel in (0.025, 0.075, 0.16):
                op = Operator(obs, rel)
                if not tests:
                    tests = validate(op)
                res = op.pursuit(14)
                scores.update({str(rel) + "-" + k: v for k, v in candidates(g, res).items()})
            truth = r["ids"]
            rows.append({k: np.sum(np.isin(np.argsort(-v)[:24], truth)) for k, v in scores.items()})
        totals = {k: int(sum(q[k] for q in rows)) for k in scores}
        metrics[str(c)] = totals
        print(c, totals["previous"], sorted(totals.items(), key=lambda x: -x[1])[:6], flush=True)
    dest = ROOT / "reports/adaptive" if reference else ROOT / ".run"
    info = dict(
        split="calibrate",
        worlds=PLAN["calibrate"][1],
        deployment="20% offline",
        analytic=tests,
        top24Hits=metrics,
        seconds=time.perf_counter() - start,
    )
    (dest / "pressure-validation.json").write_text(json.dumps(info, indent=2) + "\n")
    print("validation", tests, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--reference", action="store_true")
    run(p.parse_args().reference)
