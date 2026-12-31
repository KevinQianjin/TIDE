"""Joint, masked acquisition features. No coordinates, indices or test settings
are learned. Retain healthy hypotheses and alternative explanations for a
shared signal. Scores here cannot change the paired or local proof rules.
"""
import numpy as np
from field_design import eligible
from seven_inverse import Water, Storm, known_response, value, decompose

GRID = np.arange(1.0, 101.0) / 100.0
LOG_MASS = np.log(0.90 / 100.0 + (GRID <= 0.1) * 0.01)
LIMIT = 160
WIDTH = 36
NEIGHBOURS = 5
DIM = 10


def integrate(z, maximum, lever):
    """Log evidence vs zero from the full 1..100% physical response curve."""
    amp = maximum[:, None] * GRID * (1.0 - lever[:, None]) / (1.0 - lever[:, None] * GRID)
    log = amp * (z[:, None] - 0.5 * amp) + LOG_MASS
    peak = log.max(axis=1)
    mass = np.exp(log - peak[:, None])
    total = mass.sum(1)
    mass /= total[:, None]
    mean = mass @ GRID
    spread = np.sqrt(np.maximum(0.0, mass @ (GRID**2) - mean**2))
    return peak + np.log(total), mean, spread, mass[:, :10].sum(1), 1.0 / total


def top(values, ids, k):
    if len(ids) <= k:
        return ids
    # Only a membership partition is needed. Resolve exact ties by index.
    scores = values[ids]
    cut = np.partition(scores, len(ids) - k)[len(ids) - k]
    above = ids[scores > cut]
    return np.r_[above, ids[scores == cut][: k - len(above)]]


def pools(db):
    """Competition between alternative sites for each conditional residual."""
    keys, columns, weights, residual = decompose(db)
    for j, (i, link, amp) in enumerate(zip(keys, columns, weights)):
        if amp < 0.75:
            continue
        z = residual + link * amp
        possible = db.active & (link > 0.16) & (z > 0.0)
        score = value(z, db.limit)
        ids = np.flatnonzero(possible)
        if not len(ids):
            continue
        peak = score[ids].max()
        take = ids[score[ids] >= max(1.25, peak - 110 - 0.0006 * peak)]
        if not len(take):
            continue
        take = top(score, take, 1024)
        yield j, take, z[take], link[take], amp, len(keys), residual[take]
    # Weak isolated signatures remain eligible even when pursuit has stopped.
    score = value(residual, db.limit)
    take = top(score, np.flatnonzero(db.active & (score >= 1.4**2)), 1152)
    if len(take):
        yield -1, take, residual[take], np.zeros(len(take)), 0.0, len(keys), residual[take]


def records(db, topol, scale):
    """A provisional assignment, a calibrated neural head will re-rank it."""
    all_rows = []
    shadow = np.bincount(topol.src, weights=topol.live[topol.dst], minlength=topol.n)
    for j, ids, z, corr, anchor, num, rest in pools(db):
        limit = db.limit[ids]
        lever = db.lever[ids]
        gain = value(z, limit)
        log, mean, sd, weak, spike = integrate(z, limit, lever)
        # Evidence for a conditional source competes with the null, and with
        # sites that predict the same signals. The rate is a ranking feature.
        penalty = np.log(25000.0)
        if j >= 0:
            best = log.max()
            competition = np.maximum(-100.0, log - best)
            norm = np.log(np.sum(np.exp(competition)))
            edge = competition - norm
            presence = -np.logaddexp(0.0, penalty - best - norm)
            same = np.sum(competition > -2)
        else:
            best = log
            competition = np.zeros(len(ids))
            edge = np.zeros(len(ids))
            presence = -np.logaddexp(0.0, penalty - log)
            same = 1
        merit = presence + edge
        group = topol.group[ids]
        zz = np.clip(db.dot[ids], -1.0e6, 1.0e6)
        x = np.column_stack([
            np.log1p(np.sqrt(gain)), np.log1p(limit), np.log1p(np.maximum(z, 0.0)),
            np.clip(z - limit, -8.0, 8.0), np.clip(log - penalty, -15.0, 15.0),
            np.maximum(-30.0, edge), np.maximum(-25.0, merit), np.maximum(-25.0, competition),
            mean, np.log(0.001 + sd), weak, spike, corr, lever,
            np.log1p(db.neff[ids]), db.max_share[ids], np.log1p(db.evidence[ids]),
            np.arcsinh(zz), np.arcsinh(zz - z), np.clip(rest, -8.0, 8.0),
            np.log1p(shadow[ids]), np.log1p(topol.degree[ids]), topol.visible[group],
            topol.support[group], topol.local_noise[group], topol.spatial[group],
            np.full(len(ids), scale), np.full(len(ids), np.log1p(anchor)),
            np.full(len(ids), np.log1p(num)), np.full(len(ids), np.log1p(same)),
            np.full(len(ids), np.log1p(len(ids)) if j >= 0 else 0.0),
            np.clip(limit * 0.05 * (1.0 - lever) / (1.0 - lever * 0.05), 0.0, 30.0),
            np.clip(z / np.maximum(1e-6, limit), 0.0, 2.0),
            np.clip(z - np.round(mean * 100.0) * 0.01 * (1.0 - lever) * limit /
                    (1.0 - np.round(mean * 100.0) * 0.01 * lever), -8.0, 8.0),
            np.full(len(ids), float(j < 0)), np.log1p(np.maximum(gain - 12.0, 0.0)),
        ])
        all_rows.append((ids, x, merit, np.full(len(ids), j, dtype=int)))
    if not all_rows:
        return (np.empty(0, int), np.empty((0, WIDTH), 'f4'), np.empty(0), np.empty(0, int))
    sites, x, merit, groups = map(np.concatenate, zip(*all_rows))
    # Each site gets only one chance to request a new local measurement.
    order = np.lexsort((sites, -x[:, 0].round(6), -merit.round(6)))
    ix = np.sort(np.unique(sites[order], return_index=True)[1])[:LIMIT]
    chosen = order[ix]
    return sites[chosen], x[chosen].astype("f4"), merit[chosen], groups[chosen]


def message_edges(ids, x, groups, topol):
    """Masked peer messages connect competing and hydraulically adjacent sites."""
    n = len(ids)
    edges = np.zeros((n, NEIGHBOURS, DIM), 'f4')
    if n <= 1:
        return edges
    index = np.full(topol.n, -1, 'i4')
    index[ids] = np.arange(n)
    active = (index[topol.src] >= 0) & (index[topol.dst] >= 0)
    adjacent = np.zeros((n, n), bool)
    adjacent[index[topol.src[active]], index[topol.dst[active]]] = True
    rivals = (groups[:, None] == groups[None, :]) & (groups[:, None] >= 0)
    mask = adjacent | rivals
    np.fill_diagonal(mask, False)
    # Sort peers by relevance, prior evidence and deterministic public order.
    i, j = np.nonzero(mask)
    if not len(i):
        return edges
    order = np.lexsort((j, -adjacent[i, j].astype(int), -rivals[i, j].astype(int), i))
    i, j = i[order], j[order]
    at = np.arange(len(i))
    pos = at - np.maximum.accumulate(np.where(np.r_[True, i[:-1] != i[1:]], at, 0))
    keep = pos < NEIGHBOURS
    i, j = i[keep], j[keep]
    edges[i, pos[keep]] = np.column_stack([
        x[j, 0] - x[i, 0], x[j, 1] - x[i, 1], x[j, 4] / 10.0,
        (x[j, 6] - x[i, 6]) / 10.0, x[j, 8], x[j, 11], x[j, 12],
        adjacent[i, j], rivals[i, j], np.ones(len(i)),
    ])
    return edges


class Candidates:
    def __init__(self, route, obs, ref):
        self.route = route
        self.obs = obs
        self.reference = ref
        self.scale = float(np.clip(route.noise or 1.0, 1.0, 2.2))

    def collect(self, confirmed, excluded):
        route = self.route
        active = ~route.live & eligible(route.mode)
        if excluded:
            active[list(excluded)] = False
        known = known_response(route.mode, self.obs, self.reference, confirmed)
        if route.mode == 'drain':
            db = Storm(self.obs, self.scale, known, active, self.reference)
        else:
            db = Water(self.obs, self.scale, known, active)
        self.screened = int(np.sum(db.active))
        self.useful = int(np.sum(db.active & (db.limit >= 4.75)))
        self.peak = float(db.dot[active].max(initial=0.0))
        self.alarms = int(np.sum(active & (db.dot > 3.85)))
        ids, x, merit, groups = records(db, route, self.scale)
        edges = message_edges(ids, x, groups, route)
        if x.shape != (len(ids), WIDTH) or not np.isfinite(x).all() or not np.isfinite(edges).all():
            raise ValueError("Invalid joint hydraulic proposals")
        return ids, x, edges, merit, groups
