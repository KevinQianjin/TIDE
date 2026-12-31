"""Matrix-free, non-negative multi-source inversion on the public supply graph.
All outputs are *acquisition ranks*. The physical test is never bypassed.
"""

import ctypes as ct
from functools import lru_cache
import numpy as np
from common import NATIVE
from city_map import arrays
from graph_ops import factor, solve
from hydraulic_rank import thresholds


@lru_cache(maxsize=1)
def interface():
    api = ct.CDLL(str(NATIVE / "influence.dll"))
    if api.influence_version() != 402:
        raise ValueError("Unknown sensitivity library")
    i = np.ctypeslib.ndpointer(dtype="i4", flags=("C_CONTIGUOUS", "ALIGNED"))
    d = np.ctypeslib.ndpointer(dtype="f8", flags=("C_CONTIGUOUS", "ALIGNED"))
    api.energy.argtypes = [ct.c_int] * 3 + [i, i, d, d, i, i, d, d, d, d]
    api.energy.restype = ct.c_int
    return api


def energies(model, weights):
    net = arrays("supply")
    p = model["perm"]
    n = len(net["node"])
    m = len(net["a"])
    a, b = (np.ascontiguousarray(p[net[t]], dtype="i4") for t in ("a", "b"))
    count = len(model["idx"])
    if (
        model["ptr"].shape != (n + 1,)
        or model["diagonal"].shape != (n,)
        or model["value"].shape != (count,)
        or model["conduct"].shape != (m,)
        or weights.shape != (m, 2)
        or a.shape != (m,)
        or b.shape != (m,)
    ):
        raise ValueError("Incompatible sensitivity dimensions")
    out = np.empty((m, 3))
    wp, wq = np.ascontiguousarray(weights.T, dtype="f8")
    code = interface().energy(
        n,
        count,
        m,
        model["ptr"],
        model["idx"],
        model["value"],
        model["diagonal"],
        a,
        b,
        model["conduct"],
        wp,
        wq,
        out,
    )
    if code or not np.isfinite(out).all():
        raise ArithmeticError("Sensitivity failure " + str(code))
    return out


class Operator:
    """Two possible ends of each withdrawal. A convex mixture represents
    the unknown connection along a pipe. Use unique, de-buffered epochs."""

    def __init__(self, obs, rel=0.075, floor=0.85, model=None):
        ids, lag, quality, data, _ = obs
        d = arrays("supply")
        self.model = factor() if model is None else model
        self.ids = ids
        self.n = len(d["node"])
        self.m = len(d["a"])
        self.a, self.b = d["a"], d["b"]
        self.aa = self.a[ids]
        self.bb = self.b[ids]
        self.c = self.model["conduct"][ids]
        self.index = np.full(self.m, -1, int)
        self.index[ids] = np.arange(len(ids))
        # Dropped/buffered epochs do not count as repeated independent tests.
        distinct = np.arange(3) >= lag[:, None]
        value = np.einsum("kti,kt->ki", data.astype(float), distinct) / (3.0 - lag[:, None])
        sig = thresholds("supply")[ids].astype(float)
        self.physical = value * sig
        self.inv = 1.0 / np.sqrt(
            (sig * floor / quality[:, None]) ** 2 * (1.0 + 0.3 * lag[:, None])
            + (self.physical * rel) ** 2
        )
        self.white = self.physical * self.inv
        self.maximum = d["emitter"] * 100.0 * 8.7
        weights = np.zeros((self.m, 2))
        weights[ids] = self.inv**2
        self.energy = energies(self.model, weights)

    def back(self, target):
        p, q = (target * self.inv).T
        q0 = self.c * q
        rhs = np.bincount(self.aa, weights=0.5 * p - q0, minlength=self.n) + np.bincount(
            self.bb, weights=0.5 * p + q0, minlength=self.n
        )
        z = solve(rhs, self.model)
        first = z[self.a]
        first[self.ids] += q
        return first, z[self.b]

    def columns(self, sites, u):
        sites = np.asarray(sites, int)
        u = np.broadcast_to(u, len(sites))
        rhs = np.zeros((self.n, len(sites)))
        col = np.arange(len(sites))
        rhs[self.a[sites], col] = u
        rhs[self.b[sites], col] += 1.0 - u
        heads = solve(rhs, self.model)
        v, w = heads[self.aa], heads[self.bb]
        flow = self.c[:, None] * (w - v)
        sel = self.index[sites]
        ok = sel >= 0
        flow[sel[ok], col[ok]] += u[ok]
        return np.stack([0.5 * (v + w), flow], axis=1) * self.inv[:, :, None]

    def fit(self, upper, lower, frac=0.5):
        aa, ab, bb = self.energy.T
        p = (1.0 - frac) * lower + frac * upper
        h = (frac * frac) * aa + (2 * frac * (1 - frac)) * ab + ((1.0 - frac) ** 2) * bb
        # Regularisation discourages arbitrarily large amplitudes on
        # nearly silent sources and handles identical neighbouring signatures.
        h = np.maximum(0.0, h) + 0.0125
        x = np.minimum(self.maximum, np.maximum(0.0, p / h))
        return np.maximum(0.0, x * (2.0 * p - x * h)), x

    def score(self, rhs, flexible):
        a, b = self.back(rhs)
        strength, amp = self.fit(a, b)
        share = np.full(self.m, 0.50)
        if flexible:
            for v in (0.06, 0.94):
                h, x = self.fit(a, b, v)
                update = h > strength
                strength[update] = h[update]
                amp[update] = x[update]
                share[update] = v
        return strength, amp, share

    def pursuit(self, count=12, flexible=True, skip=(), fixed=(), minscore=5.7):
        signal = self.white
        left = signal.copy()
        # Prior confirmed sites can be included to explain known readings.
        # Their amplitudes are refitted from the remote readings only.
        used = np.zeros(self.m, bool)
        if len(skip):
            used[list(skip)] = True
        atoms = []
        active = []
        amplitude = np.zeros(count + len(fixed))
        evidence = np.zeros(self.m)
        normalized = np.zeros(self.m)
        cost = []
        for k in range(count + len(fixed)):
            gain, amp, mix = self.score(left, flexible)
            if k == 0:
                initial = np.sqrt(gain)
            gain[used] = 0.0
            i = fixed[k] if k < len(fixed) else int(np.argmax(gain))
            best = gain[i]
            if best < minscore**2 and k >= len(fixed):
                break
            # A member of a correlated cluster can offer comparable
            # explanatory power. Retain alternatives via likelihood loss.
            if k >= len(fixed):
                delta = np.maximum(0.0, best - gain)
                nearby = best / (1.0 + delta / (9.0 + 0.018 * best))
                normalized = np.maximum(normalized, gain / max(1.0, best))
                evidence = np.maximum(evidence, nearby)
            used[i] = True
            x = self.columns([i], mix[i])[:, :, 0]
            norm = np.sum(x * x) + 0.0125
            atoms.append((x, norm, i))
            amplitude[k] = amp[i]
            left -= x * amp[i]
            # Non-negative coordinate refit including the selected support.
            for _ in range(3):
                for j, (col, h, site) in enumerate(atoms):
                    delta = np.sum(left * col) - 0.0125 * amplitude[j]
                    t = max(0.0, min(self.maximum[site], amplitude[j] + delta / h))
                    left -= (t - amplitude[j]) * col
                    amplitude[j] = t
            active.append((i, float(mix[i]), float(best)))
            cost.append(float(np.sum(left**2)))
        trailing = np.sqrt(gain)
        return dict(
            initial=initial,
            explained=np.sqrt(evidence),
            normalized=normalized,
            active=active,
            trace=cost,
            residue=trailing,
            amplitudes=amplitude[: len(active)],
        )
