"""Adjoint matched filter for the public linearized pressure graph.
This is an acquisition score only. Never a Bayesian verification channel.
"""

import numpy as np
from graph_ops import factor, solve
from city_map import arrays
from hydraulic_rank import thresholds


def adjoint(ids, p, q, model):
    d = arrays("supply")
    a, b = d["a"], d["b"]
    n = len(d["node"])
    # Pressure loss = mean node drops. Inlet flow change = C*(drop_b-drop_a)
    # plus half of the local withdrawal (midpoint linearisation).
    flow = model["conduct"][ids, None] * q
    rhs = np.zeros((n, p.shape[1]))
    np.add.at(rhs, a[ids], 0.5 * p - flow)
    np.add.at(rhs, b[ids], 0.5 * p + flow)
    z = solve(rhs, model)
    y = 0.5 * (z[a] + z[b])
    y[ids] += 0.5 * q
    return y


def probe(obs, width=24):
    i, lag, quality, signal, _ = obs
    model = factor()
    # Instrument uncertainty plus a proportional robustness term. Compress
    # large changes before matching so a single trunk does not set the scale.
    scale = thresholds("supply")[i].astype("f8")
    z = signal.mean(1)
    inv = quality[:, None] / scale / np.sqrt(1.0 + 0.5 * lag[:, None] + (0.018 * z) ** 2)
    filtered = np.sign(z) * np.maximum(0.0, np.abs(z) - 1.65)
    physical = filtered * scale * inv
    rng = np.random.default_rng(90631)
    # Estimate diag(H^T R^-1 H) from fixed sensor-domain sign projections,
    # never a list of true failures. The first RHS is the adjoint observation.
    rnd = rng.integers(0, 2, (len(i), 2, width), dtype="i1") * 2.0 - 1.0
    x = np.concatenate([physical[:, :, None], rnd], axis=2) * inv[:, :, None]
    correlations = adjoint(i, x[:, 0], x[:, 1], model)
    precision = np.mean(correlations[:, 1:] ** 2, axis=1)
    g = correlations[:, 0]
    norm = np.sqrt(precision.clip(0.1))
    score = g / norm
    cap = arrays("supply")["emitter"] * 100.0 * 7.8
    amplitude = np.minimum(cap, np.maximum(0, g / precision.clip(0.1)))
    value = amplitude * (2 * g - precision * amplitude)
    return score, np.sqrt(value.clip(0)), amplitude


def fuse(score, other, k=24.0):
    n = len(score)
    nudge = np.arange(n) * 1e-13

    def top(x):
        return k / (k + np.argsort(np.argsort(-x + nudge)))

    return top(score) + top(other)
