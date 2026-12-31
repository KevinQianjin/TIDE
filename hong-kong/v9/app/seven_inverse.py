"""Blind hydraulic hypothesis search for TIDE HK v7.

Only the already paid v6 telemetry, the public linear operators and positive
local estimates enter this module. Missing stations never become observations.
The columns and all predictive scores are used for acquisition only.
"""
from functools import lru_cache
import numpy as np
from field_design import eligible
from field_match import innovations
from hydraulic_rank import thresholds
from inverse_flow import Operator
from model_field import public_data
from six_field import wet, witness, excite
from six_match import supply_projection


@lru_cache(1)
def components():
    model = wet()
    left = model["component"][model["a"]]
    right = model["component"][model["b"]]
    if not np.array_equal(left, right):
        raise ValueError("Broken public connectivity")
    left.flags.writeable = False
    return left


def observability(top, panel):
    """A component without telemetry is unobservable by the commissioning test.

    'touch' is potential support in the public sparse table, not a live
    measurement or a guarantee of sufficient signal. No location is returned.
    """
    offline = ~top.live & eligible(top.mode)
    if top.mode == "supply":
        return dict(unseen=int(offline.sum()), measured=int(len(panel)))
    group = components()
    dark = np.bincount(group, weights=top.live)[group] == 0
    ptr, sources, _, _ = witness()
    checked = np.zeros(top.n, bool)
    checked[panel] = True
    sensor = np.repeat(np.arange(top.n, dtype="i4"), np.diff(ptr))
    touched = np.zeros(top.n, bool)
    selected = np.zeros(top.n, bool)
    touched[sources[top.live[sensor]]] = True
    selected[sources[checked[sensor]]] = True
    return dict(
        unseen=int(offline.sum()),
        measured=int(len(panel)),
        disconnected=int(np.sum(offline & dark)),
        belowMap=int(np.sum(offline & ~dark & ~touched)),
        outsidePanel=int(np.sum(offline & touched & ~selected)),
        potential=int(np.sum(offline & selected)),
    )


def known_response(mode, obs, reference, confirmed):
    if not confirmed:
        return None
    sites = np.array(sorted(confirmed), dtype="i4")
    levels = np.array([confirmed[i] for i in sites], dtype=float)
    y = excite(mode, sites, np.clip(levels, 1.0, 100.0), obs[0], reference=reference)
    slots = np.maximum(0, np.arange(3)[None, :] - obs[1][:, None].astype(int))
    return y[np.arange(len(slots))[:, None], slots] / thresholds(mode)[obs[0], None, :]


def aggregate(i, v, n):
    return np.bincount(i, weights=v, minlength=n)


class Water:
    """Precision-weighted withdrawal dictionary, implicit via the public solve."""

    def __init__(self, obs, scale, known, active):
        ids, lag, grade, raw, env = obs
        projection, precision = supply_projection()
        steps = lag.astype(int)
        # Compress only the distinct epochs by GLS. A common gain error is
        # proportional to the *whole* signal, including known withdrawals.
        reading = np.einsum("ij,ijh->ih", projection[steps], raw)
        repeated = np.broadcast_to(reading[:, None, :], raw.shape)
        normal = (ids, np.zeros_like(steps), grade * precision[steps] / scale, repeated, env)
        op = self.op = Operator(normal, rel=0.026, floor=1.0)
        if known is not None:
            residual = reading - np.einsum("ij,ijh->ih", projection[steps], known)
            op.white = residual * thresholds("supply")[ids] * op.inv
        self.maximum = public_data("supply")["emitter"] * 500.0
        aa, ab, bb = op.energy.T
        self.norm = np.sqrt(np.maximum(0.0, (aa + 2 * ab + bb) * 0.25))
        self.limit = self.maximum * self.norm
        self.lever = np.zeros(op.m)
        self.active = active & (self.limit > 0.05)
        self.dot = self.project(op.white)
        self.neff = np.zeros(op.m)
        self.max_share = np.zeros(op.m)
        self.evidence = np.zeros(op.m)

    def project(self, v):
        a, b = self.op.back(v)
        return 0.5 * (a + b) / np.maximum(1.0e-14, self.norm)

    def link(self, i):
        col = self.op.columns([i], 0.5)[:, :, 0] / self.norm[i]
        return np.clip(self.project(col), -1.0, 1.0)


class Storm:
    """Sparse whitened dipoles. Scalar column amplitude is f/(1 - f*L).

    Reconstruct simultaneous confirmed restrictions exactly; use the linear
    superposition of trial dipoles for the initial multi-source search.
    """
    def __init__(self, obs, scale, known, active, ref):
        ids, lag, grade, raw, _ = obs
        n = self.n = len(active)
        ptr, source, transfer, lever = witness()
        p = wet()
        delta = ref[p["a"]] - ref[p["b"]] + p["datum"]
        # Only positive support in the actual panel can nominate a site.
        count = ptr[ids + 1] - ptr[ids]
        ix = np.repeat(ptr[ids] - np.cumsum(count) + count, count) + np.arange(count.sum())
        keep = active[source[ix]]
        ix = ix[keep]
        r = np.repeat(np.arange(len(ids), dtype="i4"), count)[keep]
        site = source[ix]
        lag = lag.astype(int)
        w = innovations()[0][lag] * grade[:, None, None] / scale
        slots = np.maximum(0, np.arange(3)[None, :] - lag[:, None])
        proj = np.einsum("ijk,ikl->ijl", w, np.eye(3)[slots])
        signal = np.einsum("ijk,ikh->ijh", w, raw if known is None else raw - known)
        # Whiten additive errors first. Gain jitter of a known strong source
        # adds rank-one temporal covariance. Apply the SAME transform to
        # observations and proposed witness templates.
        pulse = np.einsum("ijk,ik->ij", proj[r], delta[site])
        t = pulse[:, :, None] * transfer[ix, None, :]
        if known is not None:
            drift = 0.026 * np.einsum("ijk,ikh->ijh", w, known)
            energy = np.sum(drift**2, axis=1)
            den = np.sqrt(1.0 + energy)
            coeff = 1.0 / (den * (den + 1.0))
            signal -= drift * (np.sum(signal * drift, axis=1) * coeff)[:, None]
            mask = np.flatnonzero(energy.max(1)[r] > 1e-6)
            if len(mask):
                ranks = drift[r[mask]]
                z = np.sum(ranks * t[mask], axis=1) * coeff[r[mask]]
                t[mask] -= ranks * z[:, None]
        local = np.einsum("ijh,ijh->i", t, t)
        energy = aggregate(site, local, n)
        norm = np.sqrt(np.maximum(energy, 1.0e-30))
        product = np.einsum("ijh,ijh->i", t, signal[r])
        self.dot = aggregate(site, product, n) / norm
        self.lever = lever.astype(float)
        self.limit = norm / np.maximum(1.0e-10, 1.0 - self.lever)
        self.active = active & (self.limit > 0.05)
        share = local / np.maximum(energy[site], 1.0e-30)
        concentration = aggregate(site, share**2, n)
        self.neff = np.where(concentration > 0, 1.0 / np.maximum(concentration, 1e-15), 0.0)
        self.max_share = np.zeros(n)
        np.maximum.at(self.max_share, site, share)
        noise = np.sum(signal**2, axis=(1, 2)) / (2.0 * (3 - lag))
        self.evidence = np.sqrt(np.maximum(aggregate(site, noise[r] * share, n), 0.0))
        # Join witnesses lazily. Each inspected atom looks only at the
        # columns touching its own actual sensors, including remote ones.
        self.sensor = r
        self.source = site
        self.col = t.reshape(len(site), 6) / norm[site, None]
        self.ptr = np.r_[0, np.cumsum(np.bincount(r, minlength=len(ids)))]

    def link(self, i):
        used = np.flatnonzero(self.source == i)
        meters = self.sensor[used]
        counts = self.ptr[meters + 1] - self.ptr[meters]
        rows = np.repeat(self.ptr[meters] - np.cumsum(counts) + counts, counts)
        pos = rows + np.arange(counts.sum())
        cross = np.einsum("ij,ij->i", self.col[pos], np.repeat(self.col[used], counts, axis=0))
        return np.clip(aggregate(self.source[pos], cross, self.n), -1.0, 1.0)


def value(correlation, maxnorm):
    amp = np.clip(correlation, 0.0, maxnorm)
    return np.maximum(0.0, amp * (2.0 * correlation - amp))


def shrink(gram, rhs, weights, limit):
    """Bounded non-negative joint refit, including shared witnesses."""
    gram = (gram + gram.T) * 0.5
    np.fill_diagonal(gram, 1.0)
    for _ in range(12):
        biggest = 0.0
        for j in range(len(weights)):
            proposed = weights[j] + rhs[j] - gram[j] @ weights
            new = min(limit[j], max(0.0, proposed))
            biggest = max(abs(weights[j] - new), biggest)
            weights[j] = new
        if biggest < 1e-5:
            break


def decompose(db, maximum=24):
    """Propose activity groups by conditioned matched filters. No verdicts."""
    remaining = db.active.copy()
    residual = db.dot.copy()
    keys, columns = [], []
    weights = np.zeros(maximum)
    for j in range(maximum):
        energy = value(residual, db.limit)
        energy[~remaining] = 0.0
        i = int(np.argmax(energy))
        if energy[i] < 3.48**2:
            break
        remaining[i] = False
        keys.append(i)
        col = db.link(i)
        col[i] = 1.0
        columns.append(col)
        weights[j] = min(db.limit[i], max(0.0, residual[i]))
        cross = np.stack([x[keys] for x in columns])
        shrink(cross, db.dot[keys], weights[: j + 1], db.limit[keys])
        residual = db.dot.copy()
        for x, weight in zip(columns, weights):
            residual -= x * weight
    return keys, columns, weights[: len(keys)], residual
