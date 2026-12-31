"""Stress the conditional, two-hour local model.

Three independent checks are reported separately. (1) Recover starting
severity from noisy direct measurements. (2) Compare the 30 minute local
projection with a full network under static faults. (3) Score ordered
intervals against a distinct 30-second synthetic development process
whose fault and weather laws deliberately differ from those in the filter.
No field reference, no calibration to the scoring paths.
"""

import sys
import json
import argparse
import time
import hashlib
import numpy as np
from common import ROOT

sys.path.insert(0, str(ROOT / "tools"))
from city_map import arrays
from city_plans import inferred, options, WAIT, machine
from plans import perform
from adaptive_plant import AdaptiveJob
from city_plant import District
from evolution import forecast, TIMES

WORLDS = 4
K = 32
TEST = 661845563


def sample(mode, j):
    rng = np.random.default_rng([TEST, int(mode == "drain"), j])
    d = arrays(mode)
    levels = np.zeros(len(d["a"]))
    ix = rng.choice(len(levels), K, replace=False)
    levels[ix] = rng.integers(1, 101, K)
    levels[ix[:3]] = [1, 4, 100]
    env = np.full(
        len(levels) if mode == "drain" else 1,
        (25, 90, 160, 220)[j] if mode == "drain" else (88, 100, 112, 100)[j],
    )
    c = d["mid"].copy()
    c[ix[::2]] += rng.normal(0.0, 52.0, (K // 2, 2))
    return District(mode, levels, env, c, seed=TEST + 5023 * j + int(mode == "drain"))


def holdout(mode, j, ids, case, count=96):
    rng = np.random.default_rng([761900741, int(mode == "drain"), j])
    level = np.broadcast_to(case.levels[ids, None], (len(ids), count)).copy()
    shock = rng.normal(0.0, 1, level.shape)
    rate = float(case.env[0])
    steps = {}
    for k in range(1, 241):
        if mode == "supply":
            level *= 1.0 + 0.5 * np.maximum(0, 0.0021 + 0.00095 * shock)
            level += rng.normal(0, 0.030, level.shape)
            level += (rng.random(level.shape) < 0.00030) * rng.uniform(0.5, 7.0, level.shape)
        else:
            factor = (
                rate
                / 90.0
                * np.maximum(0.15, 1.0 + 0.26 * np.sin(k * 0.018) + 0.11 * rng.normal(size=level.shape))
            )
            loading = 0.012 + factor * np.maximum(0.003, 0.15 + 0.061 * shock)
            washing = 0.087 * np.power(factor, 1.40)
            level += 0.5 * (loading * (1.0 - level / 100) - washing * level / 100.0)
            level -= rng.exponential(0.7, level.shape) * (rng.random(level.shape) < 0.003 * factor)
        level = np.clip(level, 0.0, 100.0)
        if k in (120, 240):
            steps[k // 2] = level.copy()
    return steps


def evaluate(mode, j):
    a = sample(mode, j)
    t = time.monotonic()
    job = AdaptiveJob(a, "adaptive")
    job.instrument.rng = np.random.default_rng([TEST, j, 331, int(mode == "drain")])
    try:
        while job.report["pending"]:
            report = job.step()
    finally:
        job.close()
    env = inferred(mode, report)

    def run(world):
        with machine(mode, world) as sim:
            opt = perform(WAIT, world[0])
            return sim.run(opt, render=False) if mode == "drain" else sim.run(opt)

    inferred_base = run(env)
    observed = run(a.result())
    acts = {"wait": perform(WAIT, env[0])}
    for z in options(mode, report, env[0], inferred_base):
        acts[z["id"]] = perform(z, env[0])
    d = forecast(mode, report, env, inferred_base["arrays"], acts)
    metadata = dict(
        mode=mode, j=j, requested=K, located=int(len(report["points"])), status=report["status"]
    )
    if d is None:
        return dict(metadata, qualified=False, sites=[])
    ids = np.array(d["sites"])
    assert (
        len(d["plans"]) == 4 and d["times"][-1] == 120 and max(q["updates"] for q in d["filters"]) <= 3
    )
    for action, table in d["plans"].items():
        for k, values in table.items():
            x = np.asarray(values)
            assert (
                x.shape == (len(ids), len(TIMES), 3)
                and np.isfinite(x).all()
                and (x >= 0).all()
                and (np.diff(x, axis=-1) >= 0).all()
            )
            if k == "volume":
                assert (np.diff(x, axis=1) >= 0).all()
            if action != "wait":
                cut = np.array(TIMES) < min(acts[action].get("pumpDelay", 999), acts[action]["delay"])
                assert np.array_equal(x[:, cut, :], np.asarray(d["plans"]["wait"][k])[:, cut, :])
    combined = d["plans"]["wait"]
    labels = holdout(mode, j, ids, a)
    records = []
    rate = observed["arrays"][30, 3 if mode == "drain" else 2, ids] * (100 if mode == "drain" else 1.0)
    for idx, i in enumerate(ids):
        v0 = combined["severity"][idx][0]
        perf = {}
        for minutes, y in labels.items():
            lo, med, hi = combined["severity"][idx][TIMES.index(minutes)]
            actual = y[idx]
            perf[str(minutes)] = dict(
                q=[lo, med, hi],
                mae=float(np.abs(actual - med).mean()),
                frozenMAE=float(np.abs(actual - v0[1]).mean()),
                inBand=float(np.mean((actual >= lo) & (actual <= hi))),
                paths=len(actual),
            )
        records.append(
            dict(
                site=int(i),
                initial=int(a.levels[i]),
                initialQ=v0,
                staticImpact30=float(rate[idx]),
                modelImpact30=combined["impact"][idx][TIMES.index(30)],
                future=perf,
            )
        )
    return dict(
        metadata,
        qualified=True,
        balance=d["relativeBalance"],
        trueBalance=observed["metrics"]["error"],
        sites=records,
        seconds=round(time.monotonic() - t, 2),
    )


def aggregate(cases):
    arms = {}
    for m in ("supply", "drain"):
        rows = [r for r in cases if r["mode"] == m]
        data = [p for r in rows for p in r["sites"]]
        z = dict(
            confirmedSites=len(data),
            requestedSites=len(rows) * K,
            worlds=len(rows),
            qualified=sum(x["qualified"] for x in rows),
            initialMAE=float(np.mean([abs(s["initial"] - s["initialQ"][1]) for s in data])),
            staticImpactUnit="L/s" if m == "supply" else "cm",
            staticImpact30MAE=float(
                np.mean([abs(s["staticImpact30"] - s["modelImpact30"][1]) for s in data])
            ),
            staticImpact30MaxError=float(
                np.max([abs(s["staticImpact30"] - s["modelImpact30"][1]) for s in data])
            ),
            fullBalance=max(r["trueBalance"] for r in rows if r["qualified"]),
            forecast={},
        )
        if m == "drain":
            z["envelopeBalance"] = max(r["balance"] for r in rows if r["qualified"])
        for t in ("60", "120"):
            z["forecast"][t] = {
                k: round(float(np.mean([s["future"][t][k] for s in data])), 7)
                for k in ("mae", "frozenMAE", "inBand")
            }
        arms[m] = z
    return arms


def main(reference, replay=False):
    global TEST
    if replay:
        TEST = 99830149
    results = []
    for mode in ("supply", "drain"):
        for j in range(WORLDS):
            r = evaluate(mode, j)
            print(mode, j, r["status"], r["located"], r.get("seconds"), flush=True)
            results.append(r)
    summary = aggregate(results)
    out = dict(
        scope="conditional on direct confirmation, synthetic sensitivity study only",
        worldSeed=TEST,
        forecastSeed=761900741,
        source=hashlib.sha256((ROOT / "app/evolution.py").read_bytes()).hexdigest(),
        metrics=summary,
        cases=results,
    )
    for m in summary:
        print(m, summary[m], flush=True)
    dest = ROOT / ("reports/adaptive" if reference else ".run")
    (dest / ("evolution-paired.json" if replay else "evolution.json")).write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n", encoding="ascii"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--reference", action="store_true")
    p.add_argument("--replay", action="store_true")
    opt = p.parse_args()
    main(opt.reference, opt.replay)
