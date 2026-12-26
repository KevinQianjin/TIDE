"""Counterfactual simulation. Planning has no plant or hidden-case dependency."""

import numpy as np
from common import capacity, simple
import drain
import supply


def impact(z, loss, env, plan=None, render=True):
    if z["mode"] == "supply":
        return supply.simulate(z, loss, env, plan)
    return drain.simulate(z, loss, env, plan, render=render)


def options(z, belief):
    if belief["status"] != "located":
        return []
    points = belief["points"]
    n = len(points)
    m = belief["severity"]
    extra = min(8, (n - 1) * 1.5)
    if z["mode"] == "drain":
        # Parallel response teams. Times and costs are simulation parameters.
        hot = sorted(points, key=lambda k: m[k] * capacity(z["links"][k]), reverse=True)[:3]
        return [
            dict(id="jet", delay=round(4 + extra), cost=3 * n, work=points),
            dict(id="rod", delay=round(8 + extra), cost=6 * n, work=points),
            dict(
                id="pump",
                delay=round(8 + extra),
                pumpDelay=3,
                pumps=hot,
                cost=6 * n + 7 * len(hot),
                work=points,
            ),
        ]
    heavy = [i for i in points if m[i] > 60]
    return [
        dict(id="clamp", delay=round(4 + extra), cost=2 * n, work=points),
        dict(id="renew", delay=round(10 + extra), cost=7 * n, work=points),
        dict(id="mixed", delay=round(6 + extra), cost=3 * n + 3 * len(heavy), work=points, heavy=heavy),
    ]


def perform(option, initial):
    """The actuator applies the same rule to hypothetical and real simulator states.
    An untreated fault persists. Never use the predicted residual as ground truth."""
    after = np.array(initial, dtype=float)
    for i in option.get("work", []):
        method = option["id"]
        if method == "jet":
            after[i] = max(0, after[i] - 56)
        elif method == "clamp" or (method == "mixed" and i not in option["heavy"]):
            after[i] = max(0, after[i] - 60)
        elif method in ("rod", "pump", "renew", "mixed"):
            after[i] = 0.0
    return dict(**option, after=simple(after, 3))


def risk(z, metrics, opt):
    delay = opt["delay"]
    cost = opt["cost"]
    rest = sum(opt["after"])
    if z["mode"] == "drain":
        return (
            0.048 * metrics["volume"]
            + 0.08 * metrics["waterHeld"]
            + 0.042 * metrics["road"]
            + 1.5 * metrics["maxDepth"]
            + 0.9 * metrics["finalDepth"]
            + 0.67 * rest
            + 0.95 * cost
            + 0.18 * delay
        )
    return (
        1.1 * metrics["volume"]
        + 6 * metrics["low"]
        + 3 * max(0, 18 - metrics["pressure"])
        + 1.6 * metrics["loss"]
        + 0.9 * rest
        + cost
        + 0.15 * delay
    )


def forecast(z, belief):
    """Create a paired reference and interventions entirely from the posteriors."""
    env = belief["env"]
    loss = np.asarray(belief["severity"])
    base = dict(id="wait", cost=0, delay=0, work=[])
    plans = [base] + options(z, belief)
    rows = []
    for spec in plans:
        counter = perform(spec, loss)
        result = impact(z, loss, env, counter)
        score = risk(z, result["metrics"], counter)
        rows.append(dict(**counter, **result, score=round(score, 2)))
    if len(rows) > 1:
        choice = min(rows[1:], key=lambda a: a["score"])
        recommended = choice["id"]
    else:
        recommended = "wait"
    # Two deterministic sensitivity cases, not a calibrated probability interval.
    # Pair the endpoints of marginal 90% intervals with a small gauge perturbation.
    ranges = []
    for side, sign in [("lo", -1.0), ("hi", 1.0)]:
        alt = np.array(belief[side])
        if belief["status"] == "uncertain" and sign > 0:
            alt = np.where((np.asarray(belief["prob"]) > 0.025) & (alt == 0), 10.0, alt)
        profile = np.clip(np.array(env) + sign * (2.5 if z["mode"] == "drain" else 2.0), 0, 220)
        trial = impact(z, alt, profile, render=False)
        ranges.append(trial["metrics"])
    return dict(
        choices=rows,
        recommended=recommended,
        sensitivity=ranges,
        provisional=belief["status"] == "uncertain",
        engine="SWMM 5.2.4" if z["mode"] == "drain" else "EPANET 2.2",
    )


def verify(z, true_loss, env, report, selected):
    if selected["id"] == "wait":
        raise ValueError("Select an intervention")
    spec = next(p for p in options(z, report) if p["id"] == selected["id"])
    action = perform(spec, true_loss)
    replay = impact(z, true_loss, env, action)
    key = "maxDepth" if z["mode"] == "drain" else "pressure"
    delta = round(replay["metrics"][key] - selected["metrics"][key], 3)
    actual = set(np.flatnonzero(true_loss))
    found = set(report["points"])
    return dict(
        **replay,
        delta=delta,
        metric=key,
        match=found == actual,
        missed=len(actual - found),
        extra=len(found - actual),
        predicted=selected["metrics"][key],
        observed=replay["metrics"][key],
        volumeError=round(replay["metrics"]["volume"] - selected["metrics"]["volume"], 3),
    ), action["after"]
