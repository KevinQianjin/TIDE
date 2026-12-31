"""Choose *available* hydraulic channels without access to their future readings.

Maximise marginal coverage of unsupported neighbours with a local sensitivity
proxy and diminishing returns. Every method in the paired study receives the
same panel at the same per-channel price. No value here is a measurement.
"""

from functools import lru_cache
import numpy as np
from adaptive_meter import graph
from common import DATA
from model_field import public_data, MAX_FIELD


@lru_cache(2)
def eligible(mode):
    n = len(graph(mode)["head"])
    allowed = np.ones(n, dtype=bool)
    if mode == "supply":
        # Public map metadata. A model-only supply tie or reservoir is a
        # useful control sensor, but cannot be a private challenge target.
        with np.load(DATA / "adaptive/supply-eligible.npz", allow_pickle=False) as f:
            allowed[:] = False
            allowed[f["links"]] = True
    elif mode != "drain":
        raise ValueError("Unknown network")
    allowed.flags.writeable = False
    return allowed


@lru_cache(2)
def influence(mode):
    p = public_data(mode)
    net = graph(mode)
    a, b = p["a"], p["b"]
    degree = np.diff(net["edgePtr"])
    u = np.repeat(np.arange(len(a), dtype=np.int32), degree)
    v = net["edgeIdx"]
    if mode == "drain":
        return u, v, None, degree
    common = np.where((a[u] == a[v]) | (a[u] == b[v]), a[u], b[u])
    c = p["conduct"]
    n = int(max(a.max(), b.max())) + 1
    fan = np.bincount(a, c, minlength=n) + np.bincount(b, c, minlength=n)
    total = np.maximum(fan[common], 1.0e-9)
    noise = p["noise"][u]
    # A small withdrawal propagates according to branch conductances.
    # Also value a weak but unique witness on an otherwise silent branch.
    height = 100.0 * p["emitter"][v] / total
    strength = height * np.hypot(0.5 / noise[:, 0], c[u] / noise[:, 1])
    score = 0.30 + 0.70 * strength / (strength + 5.0)
    return u, v, score.astype("f4"), np.minimum(degree, 6)


def panel(mode, live, z):
    ids = np.flatnonzero(live)
    if len(ids) <= min(512, MAX_FIELD):
        return ids.tolist()
    u, v, gain, degree = influence(mode)
    n = len(live)
    unsupported = ~live & eligible(mode)
    useful = live[u] & unsupported[v]
    strong = z > 4.8
    follow = np.bincount(u, weights=strong[v], minlength=n)
    adjacent = np.bincount(u[useful], minlength=n)
    candidates = int(np.sum(live & ((adjacent > 0) | strong | (follow > 0))))
    limit = min(MAX_FIELD, len(ids), max(512, candidates + min(1024, len(ids) // 16)))
    if len(ids) < 0.70 * n:
        limit = min(MAX_FIELD, len(ids))
    if limit == len(ids):
        return ids.tolist()
    if mode == "drain" and np.any(unsupported):
        from drain_design import design

        return design(live, z, limit)
    if mode == "drain":
        return ids[:limit].tolist()
    # The deterministic control sample spreads ties around the public map.
    ties = ((ids.astype("i8") * 48271 + 73) % 2147483647) % 8191
    base = np.zeros(n)
    base[ids] = (ties / 8191 + degree[ids] * 0.12) * 0.002
    base += 0.025 * strong + 0.012 * (follow > 0)
    src, dst = u[useful], v[useful]
    weights = gain[useful].astype(float)
    taken = np.zeros(n, bool)
    # Reconsider overlaps after each block. A second strong instrument on
    # the same missing branch is worth less than its first measurement.
    iterations = 10 if len(src) > limit else 1
    block = (limit + iterations - 1) // iterations
    for start in range(0, limit, block):
        support = np.bincount(dst, weights=weights * taken[src], minlength=n)
        benefit = weights / (1.0 + 3.5 * support[dst])
        merit = np.bincount(src, weights=benefit, minlength=n) + base
        remaining = ids[~taken[ids]]
        order = np.lexsort((remaining, -merit[remaining]))
        taken[remaining[order[: min(block, limit - start)]]] = True
    return np.flatnonzero(taken).tolist()
