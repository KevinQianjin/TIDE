"""A small observation graph for each proposed visit.

One edge joins a missing candidate to a station that actually responded.
A token describes one *distinct* observed time at that station together with
a physical single-site prediction. Neither a label nor an address is a feature.
"""

import numpy as np
from graph_ops import solve
from field_design import eligible
from field_match import intensity
from field_priority import attributes, graph_rank
from fused_rank import evaluate
from expert_policy import context, rank
from six_match import subtract, drain_match, water_match, reference
from six_field import HEAD, wet
from model_field import public_data

K = 4
DIM = 12
WIDTH = 28
SHORTLIST = 96


def supply_edges(sites, obs, scale):
    """Use exact pressure/flow derivatives only on the limited shortlist."""
    ids, lag, grade, _, _ = obs
    p = public_data("supply")
    a, b = p["a"], p["b"]
    u, v = a[ids], b[ids]
    cost = np.maximum(1.0e-6, p["noise"][ids] * scale)
    weight = grade**2 * (3.0 - lag)
    k = min(K, len(ids))
    where = np.zeros((len(sites), K), int)
    values = np.zeros((len(sites), K, 3, 2), float)
    active = np.zeros((len(sites), K), bool)
    for start in range(0, len(sites), 24):
        s = sites[start : start + 24]
        col = np.arange(len(s))
        rhs = np.zeros((len(p["perm"]), len(s)))
        rhs[a[s], col] = p["emitter"][s] * 250.0
        rhs[b[s], col] += p["emitter"][s] * 250.0
        h = solve(rhs)
        x, y = h[u], h[v]
        dh = 0.5 * (x + y) / cost[:, 0, None]
        dq = p["conduct"][ids, None] * (y - x) / cost[:, 1, None]
        power = (dh**2 + dq**2) * weight[:, None]
        # Stable ties ensure portable rankings for equally informative meters.
        chosen = np.empty((len(s), k), int)
        for j in col:
            z = power[:, j]
            cut = np.partition(z, len(ids) - k)[len(ids) - k]
            high = np.flatnonzero(z > cut)
            bar = np.r_[high, np.flatnonzero(z == cut)[: k - len(high)]]
            chosen[j] = bar[np.lexsort((bar, -z[bar]))]
        slots = np.maximum(0, np.arange(3)[None, None, :] - lag[chosen, None].astype(int))
        test = np.stack([dh[chosen, col[:, None]], dq[chosen, col[:, None]]], axis=-1)
        sl = slice(start, start + len(s))
        values[sl, :k] = test[:, :, None, :] * HEAD[slots][:, :, :, None]
        where[sl, :k] = chosen
        active[sl, :k] = power[chosen, col[:, None]] > 0.001
    return where, values, active


def drain_edges(sites, parts):
    """Take the four largest sensitivity-weighted hydraulic witnesses."""
    source, sensor, energy, dx, weights, lever = parts
    key = np.full(len(lever), -1, int)
    key[sites] = np.arange(len(sites))
    j = np.flatnonzero((key[source] >= 0) & (energy > 1.0e-8))
    j = j[np.lexsort((sensor[j], -energy[j], key[source[j]]))]
    i = key[source[j]]
    positions = np.arange(len(i))
    index = positions - np.maximum.accumulate(
        np.where(np.r_[True, i[1:] != i[:-1]][: len(i)], positions, 0)
    )
    valid = index < K
    r, c, j = i[valid], index[valid], j[valid]
    where = np.zeros((len(sites), K), int)
    active = np.zeros_like(where, bool)
    values = np.zeros((len(sites), K, 3, 2))
    where[r, c] = sensor[j]
    active[r, c] = True
    values[r, c] = dx[j, :, None] * weights[j, None, :] / (1.0 - lever[source[j], None, None])
    return where, values, active


def evidence_graph(mode, sites, obs, scale, parts, fit):
    ids, lag, grade, y, _ = obs
    if mode == "drain":
        ix, x, valid = drain_edges(sites, parts)
        p = wet()
        lever = parts[-1][sites]
        level = fit[sites, 3]
        amt = level * (1.0 - lever) / (1.0 - level * lever)
    else:
        ix, x, valid = supply_edges(sites, obs, scale)
        p = public_data(mode)
        amt = np.clip(fit[sites, 3], 0.0, 1.0)
    # Links may be separated by several hops. The forwarding direction
    # of a shared junction is public graph metadata.
    u, v = p["a"][sites, None], p["b"][sites, None]
    a, b = p["a"][ids[ix]], p["b"][ids[ix]]
    sign = (u == b).astype(float) - (v == a).astype(float)
    edge = (u == a) | (v == b) | (u == b) | (v == a)
    ok = valid[:, :, None] & (np.arange(3)[None, None, :] >= lag[ix, None])
    stamp = np.maximum(0, np.arange(3)[None, None, :] - lag[ix, None])
    seen = y[ix] * grade[ix, None, None]
    expected = x * grade[ix, None, None]
    residual = seen - amt[:, None, None, None] * expected
    nodes = np.zeros((len(sites), K, 3, DIM), "f4")
    nodes[:, :, :, :6] = np.arcsinh(np.concatenate([seen, expected, residual], axis=-1)) * 0.34
    nodes[:, :, :, 6] = grade[ix, None]
    nodes[:, :, :, 7] = lag[ix, None] * 0.5
    nodes[:, :, :, 8] = stamp * 0.5
    nodes[:, :, :, 9] = edge[:, :, None]
    nodes[:, :, :, 10] = sign[:, :, None]
    nodes[:, :, :, 11] = 1.0
    nodes[~ok] = 0.0
    return nodes


class Proposals:
    """Freeze the candidate features before a subsequent local visit."""

    def __init__(self, top, observations):
        self.top = top
        self.obs = observations
        self.scale = float(np.clip(top.noise or 1.0, 1.0, 2.2))
        self.ref = reference(top.mode, self.obs)
        self.peak = 0.0
        self.alarms = self.screened = 0
        self.raw = np.zeros(top.n)
        self.fitted = np.zeros(top.n)
        self.info = np.zeros(top.n)
        self.covered = 0

    def collect(self, confirmed, excluded):
        top = self.top
        active = ~top.live & eligible(top.mode)
        if excluded:
            active[list(excluded)] = False
        obs = subtract(top.mode, self.obs, confirmed, self.scale, self.ref)
        strength = intensity(obs)
        self.peak = float(np.max(strength, initial=0.0))
        self.alarms = int(np.sum(strength >= 3.85))
        if top.mode == "drain":
            fit, parts = drain_match(obs, active, self.scale, self.ref)
            keep = (fit[:, 0] >= 2.65) & (fit[:, 1] >= 2.65)
            self.info = fit[:, 2]
        else:
            fit = water_match(obs, active, self.scale)
            keep = (fit[:, 0] >= 0.48) & (fit[:, 1] >= 3.05)
            self.info = fit[:, 4]
            parts = None
        self.covered = int(np.sum(active & (self.info >= 4.75)))
        self.fitted = fit[:, 0]
        pool = np.flatnonzero(active & keep)
        self.screened = len(pool)
        if not len(pool):
            return pool, np.zeros((0, WIDTH), "f4"), np.zeros((0, K, 3, DIM), "f4")
        self.raw = graph_rank(top, obs)
        feat = attributes(top, obs, strength, fit, self.raw, pool)
        env = context(top, pool)
        fused = evaluate(top.mode, feat)
        old = rank(top.mode, feat, env, fused)
        features = np.column_stack([feat, env, fused, old]).astype("f4")
        if len(pool) > SHORTLIST:
            # Preserve both hydraulic and learned proposals. Use only
            # public measurements to narrow the expensive graph expansion.
            if top.mode == "supply":
                merit = old + 0.3 * feat[:, 0]
            else:
                merit = feat[:, 0] + 0.07 * np.clip(old, -4, 4)
            chosen = np.lexsort((pool, -merit.round(5)))[:SHORTLIST]
            pool, features = pool[chosen], features[chosen]
        edges = evidence_graph(top.mode, pool, obs, self.scale, parts, fit)
        if not np.isfinite(features).all() or not np.isfinite(edges).all():
            raise ValueError("Invalid response features")
        return pool, features, edges
