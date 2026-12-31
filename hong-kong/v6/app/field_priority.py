"""Acquisition ranks from returned telemetry, separate from ExactBelief.

The same measurement is allowed to inform several *proposals*. No result
from this module can count as confirmation, a likelihood or a negative.
"""

import numpy as np
import expert_policy
from field_graph import predict, vector
from fused_rank import evaluate
from transfer_rank import transfer_match
from field_design import eligible
from field_match import drainage_projection, intensity, metrics, water_match
from hydraulic_rank import thresholds
from model_field import EPOCHS, public_data, response

# Development screening parameters for proposals. Only ExactBelief can
# confirm a location. The original direct-test rules remain unchanged.
ALARM = 3.85
MIN_FIT = 3.85
CROSS_LINK = 2.90


def best(indices, scores, budget):
    if len(indices) <= budget:
        return indices
    return indices[np.lexsort((indices, -scores[indices]))[:budget]]


def neighbours(top, ids, depth):
    mask = np.zeros(top.n, bool)
    mask[ids] = True
    for _ in range(depth):
        mask |= top.adjacent(mask) > 0
    return np.flatnonzero(mask)


def drain_templates(route, obs, strength, missing):
    """Fit small storage perturbations around actual anomalous stations.

    A bounded local subgraph permits batching competing hypotheses without
    forming a Hong Kong by Hong Kong Jacobian. Truncated edges are a ranking
    approximation, never used to certify a negative.
    """
    ids = obs[0]
    model = public_data("drain")
    signal = np.zeros(route.n)
    signal[ids] = strength
    hot = best(ids[strength >= ALARM], signal, 64)
    fits = metrics(route.n)
    if not len(hot):
        return fits
    near = neighbours(route, hot, 4)
    candidates = near[missing[near]]
    if not len(candidates):
        return fits
    proximity = signal.copy()
    for _ in range(3):
        proximity += route.adjacent(proximity) / np.maximum(route.degree, 1)
    candidates = best(candidates, proximity, 196)
    # Two extra rings damp artificial reflections at a cropped boundary.
    edges = neighbours(route, candidates, 3)
    if len(edges) > 2600:
        edges = np.union1d(candidates, best(edges, proximity, 2300))
    _, meas_idx, edge_idx = np.intersect1d(ids, edges, return_indices=True)
    if not len(meas_idx):
        return fits
    a0, b0 = model["a"][edges], model["b"][edges]
    nodes, inverse = np.unique(np.r_[a0, b0], return_inverse=True)
    a, b = np.split(inverse, 2)
    step = model["step"][nodes, None]
    c = model["conduct"][edges, None]
    mask = meas_idx
    observed, project = drainage_projection(obs, mask)
    # Three anchors cover low, medium and near-complete restrictions.
    for begin in range(0, len(candidates), 32):
        sites = candidates[begin : begin + 32]
        ix = np.repeat(np.searchsorted(edges, sites), 3)
        width = len(ix)
        columns = np.arange(width)
        frac = np.tile([0.25, 0.73, 0.97], len(sites))
        conduct = np.broadcast_to(c, (len(edges), width)).copy()
        conduct[ix, columns] *= 1 - frac
        drive = model["discharge"][edges[ix]] * frac[:, None]
        h = np.zeros((len(nodes), width))
        series = np.empty((len(mask), 3, 2, width))
        left = (a[:, None] * width + columns).ravel()
        right = (b[:, None] * width + columns).ravel()
        clock = 0
        for slot, end in enumerate(EPOCHS):
            while clock < end:
                q = conduct * (h[b] - h[a])
                q[ix, columns] += drive[:, slot]
                diff = np.bincount(left, q.ravel(), minlength=h.size) - np.bincount(
                    right, q.ravel(), minlength=h.size
                )
                h += step * diff.reshape(h.shape)
                clock += 1
            series[:, slot, 0] = 0.5 * (h[a[edge_idx]] + h[b[edge_idx]])
            series[:, slot, 1] = 1000.0 * q[edge_idx]
        phi = project(series)
        energy = np.sum(phi * phi, axis=0) + 0.02
        corr = observed @ phi
        amp = np.clip(corr / energy, 0, 1.0 / frac)
        gain = np.maximum(0.0, amp * (2 * corr - amp * energy))
        chosen = 3 * np.arange(len(sites)) + np.argmax(gain.reshape(-1, 3), 1)
        fits[sites, 0] = np.sqrt(gain[chosen])
        fits[sites, 1] = corr[chosen] / np.sqrt(energy[chosen])
        fits[sites, 2] = np.sqrt(gain.reshape(-1, 3).min(1))
        fits[sites, 3] = amp[chosen] * frac[chosen]
        fits[sites, 4] = np.sqrt(energy[chosen]) / frac[chosen]
        fits[sites, 5] = frac[chosen]
    return fits


def remove_supported(mode, obs, confirmed, scale):
    """Account for the response already explained by real direct checks."""
    ids, lag, grade, delta, rain = obs
    if confirmed:
        sites = np.array(sorted(confirmed), dtype="i4")
        levels = np.array([confirmed[i] for i in sites])
        known = response(mode, sites, levels, ids)
        slots = np.maximum(0, np.arange(3)[None, :] - lag[:, None].astype(int))
        expected = known[np.arange(len(ids))[:, None], slots] / thresholds(mode)[ids, None, :]
        # Separate commissioning tolerance from random measurement noise.
        sigma = np.sqrt(scale**2 + (0.035 * expected) ** 2)
        delta = ((delta - expected) / sigma).astype("f4")
    else:
        delta = (delta / scale).astype("f4")
    return ids, lag, grade, delta, rain


def graph_rank(top, obs):
    return predict(top.mode, vector(top.mode, obs, top.live))


def candidates(top, obs, mask, scale):
    strength = intensity(obs)
    fit = (
        water_match(obs, mask, scale, MIN_FIT)
        if top.mode == "supply"
        else transfer_match(obs, mask, scale, drain_templates(top, obs, strength, mask))
    )
    return strength, fit


def screen(mode, fit):
    """Candidate generation only. Every decision still needs a paid visit."""
    if mode == "drain":
        return (fit[:, 0] >= CROSS_LINK) & (fit[:, 1] >= CROSS_LINK)
    return (fit[:, 0] >= 1.0) & (fit[:, 1] >= MIN_FIT)


def attributes(top, obs, strength, fit, raw, sites):
    """Small, site-local feature bank. No site IDs or coordinates."""
    ids, lag, grade, data, _ = obs
    node = np.zeros(top.n)
    node[ids] = strength
    # strongest and mean witness out to three links
    shells = []
    for _ in range(3):
        adj = top.adjacent(node) / np.maximum(1.0, top.degree)
        neighbour = np.zeros_like(node)
        np.maximum.at(neighbour, top.src, node[top.dst])
        shells.extend([np.log1p(neighbour[sites]), np.log1p(adj[sites])])
        node = np.maximum(node, neighbour)
    group = top.group[sites]
    measured = np.zeros(top.n)
    measured[ids] = grade * (3 - lag) / 3
    support = top.adjacent(measured)[sites]
    alt = np.zeros(top.n)
    np.maximum.at(alt, top.src, fit[top.dst, 0])
    relative = np.log1p(fit[sites, 0]) - np.log1p(alt[sites])
    physical = np.log1p(np.maximum(0, fit[sites]))
    x = np.column_stack(
        [
            physical,
            raw[sites],
            relative,
            np.log1p(support),
            np.log1p(top.degree[sites]),
            top.visible[group],
            top.support[group],
            top.local_noise[group],
            top.spatial[group],
            *shells,
        ]
    )
    if not np.isfinite(x).all():
        raise ValueError("Non-finite proposal")
    return x.astype("f4")


class FieldPriority:
    def __init__(self, route, obs):
        self.route = route
        self.obs = obs
        self.scale = float(np.clip(route.noise or 1.0, 1.0, 2.2))
        self.learned = route.strategy != "adaptive"
        self.raw = (
            graph_rank(route, remove_supported(route.mode, obs, {}, self.scale))
            if self.learned
            else np.zeros(route.n)
        )
        self.physical = np.zeros(route.n)
        self.listed = np.empty(0, dtype=int)
        self.score = np.zeros(route.n)
        self.pool = np.empty(0, dtype=int)
        self.fused = np.zeros(route.n)
        self.features = None
        self.fusions = 0
        self.alarm = 0
        self.peak = 0.0

    def refresh(self, confirmed, excluded):
        top = self.route
        obs = remove_supported(top.mode, self.obs, confirmed, self.scale)
        top.revisions += 1
        mask = ~top.live & eligible(top.mode)
        if excluded:
            mask[list(excluded)] = False
        self.listed = np.empty(0, dtype=int)
        self.pool = self.listed
        if not np.any(mask):
            return
        strength, fit = candidates(top, obs, mask, self.scale)
        self.alarm = int(np.sum(strength >= ALARM))
        self.peak = float(np.max(strength, initial=0.0))
        self.physical = fit[:, 0]
        pool = np.flatnonzero(mask & screen(top.mode, fit))
        if not len(pool):
            return
        if confirmed and self.learned:
            self.raw = graph_rank(top, obs)
        self.pool = pool
        if top.strategy in ("hybrid", "auto"):
            self.fusions += 1
            x = attributes(top, obs, strength, fit, self.raw, pool)
            self.features = x
            self.fused[pool] = evaluate(top.mode, x)
        self.reweight()

    def reweight(self):
        if not len(self.pool):
            return
        route = self.route
        sites = self.pool
        # All four dispatch thresholds were fitted at the same initial
        # candidate budget on separate development episodes. Controls and
        # ambiguous repeats retain priority in the physical observer.
        arm = route.strategy
        graph = self.raw[sites].astype(float)
        merit = np.minimum(np.log1p(self.physical[sites]).astype("f4").astype(float), np.log1p(500.0))
        fused = self.fused[sites]
        adjusted = None
        if arm == "auto":
            context = expert_policy.context(route, sites)
            adjusted = expert_policy.rank(route.mode, self.features, context, fused)
        priority = expert_policy.acquisition(arm, merit, graph, fused, adjusted)
        cut = expert_policy.parameters(route.mode)[1][expert_policy.ARMS.index(arm)]
        useful = priority >= cut
        self.score[sites] = priority
        self.listed = best(sites[useful], self.score, 96)

    def billing(self):
        return dict(
            alarms=self.alarm,
            peak=round(self.peak, 3),
            shortlist=len(self.listed),
            graphUsed=self.learned,
            fusionUpdates=self.fusions,
            screened=len(self.pool),
        )
