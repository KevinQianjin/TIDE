"""Distinguish an isolated source from health and competing sources.

Inputs are restricted to public calibration and the existing signed readings.
A distance is a design diagnostic, not posterior odds or a local measurement.
"""
from itertools import combinations

import numpy as np

from eight_physics import lookup, gradient, operator
from field_match import innovations
from six_field import wet
from seven_inverse import components

# A design separation in units of nominal instrument noise, not a decision rule.
SEPARATION = 4.75
LEVELS = (1, 5, 9, 25, 50, 100)


def signatures(ref, sources, rows, lag, grade, scale):
    """Whitened two-channel Jacobians on distinct epochs. Shape [site,row,6]."""
    sites = np.asarray(sources, dtype=np.int32)
    rows = np.asarray(rows, dtype=np.int32)
    lag = np.asarray(lag, dtype=int)
    grade = np.asarray(grade, dtype=float)
    n = len(components())
    if (not (0 < len(sites) <= n and len(rows) and scale > 0)
            or rows.shape != lag.shape or lag.shape != grade.shape
            or not np.all((lag >= 0) & (lag <= 2) & (grade > 0) & (grade <= 1.00001))
            or not np.all((sites >= 0) & (sites < n)) or not np.all((rows >= 0) & (rows < n))
            or np.unique(rows).size != len(rows) or np.intersect1d(sites, rows).size):
        raise ValueError("Invalid source and receiver sets")
    net = wet()
    response = lookup(sites, rows)
    response[:, :, 1] *= 1000 * net["conduct"][rows, None]
    response /= net["noise"][rows, None, :]
    slot = np.maximum(0, np.arange(3)[None, :] - lag[:, None])
    w = innovations()[0][lag] * (grade / scale)[:, None, None]
    timing = np.einsum("rij,rjk->rik", w, np.eye(3)[slot])
    values = np.einsum("rij,sj,rsc->sric", timing, gradient(ref, sites), response,
                       optimize=True).reshape(len(sites), len(rows), 6)
    if not np.isfinite(values).all():
        raise ValueError("Invalid hydraulic response")
    return values, operator().lever[sites]


def amplitudes(lever, levels):
    f = np.asarray(levels, dtype=float)[:, None] / 100.
    if not np.all((f > 0) & (f <= 1)) or not np.all(np.asarray(lever) < 1.):
        raise ValueError("Nonphysical source strength")
    return f / (1. - f * np.asarray(lever, dtype=float)[None, :])


def separation(gram, lever, levels=LEVELS):
    """Minimum squared distance to healthy or a different location, ANY 0..100%.

    The forward model is nonlinear in severity but the amplitude is monotone.
    This therefore solves each continuous nuisance fit by a clipped projection.
    Does not use actual damage levels. The nominal one-fault model intentionally
    makes no guarantee for interacting failures, saturation, or gain drift.
    """
    gram = np.asarray(gram, dtype=float)
    n = len(lever)
    if not n or gram.shape != (n, n) or not np.isfinite(gram).all():
        raise ValueError("Invalid comparison set")
    diag = np.maximum(np.diag(gram), 0.)
    amp = amplitudes(lever, levels)
    direct = amp ** 2 * diag
    cap = amplitudes(lever, [100])[0]
    closest = direct.copy()
    rival = np.full(direct.shape, -1, dtype=int)
    cross = np.maximum(gram, 0.)
    np.fill_diagonal(cross, 0.)
    for h, weights in enumerate(amp):
        dots = cross * weights[:, None]
        best = np.minimum(cap, dots / np.maximum(1.e-240, diag))
        decrease = best * (2. * dots - best * diag)
        index = np.argmax(decrease, axis=1)
        benefit = decrease[np.arange(n), index]
        rival[h] = np.where(benefit > 1.e-14, index, -1)
        closest[h] = np.maximum(0., direct[h] - benefit)
    return direct, closest, rival


def test_cover(columns, lever, budget, levels=LEVELS):
    """Small exact selection. The panel is fixed, only received data are masked.

    Each alternative is a complete device row (all channels together).
    A fault earns 1 if separable from health AND every specified rival.
    Full row budget is retained. Ties use public order. For research only.
    """
    size = len(columns)
    if not 0 < budget <= size <= 12:
        raise ValueError("Use exact search on small cases only")
    energy = np.trace(columns, axis1=1, axis2=2)
    by_energy = tuple(sorted(np.argsort(-energy, kind="stable")[:budget].tolist()))
    best, naive, detect, upper = None, None, None, None
    total = 0
    for group in combinations(range(size), budget):
        g = np.sum(columns[list(group)], axis=0)
        h, c, _ = separation(g, lever, levels)
        scores = (int((c >= SEPARATION**2).sum()), int((h >= SEPARATION**2).sum()))
        if best is None or scores > best[0]:
            best = scores, group
        if detect is None or scores[::-1] > detect[0][::-1]:
            detect = scores, group
        if group == by_energy:
            naive = scores
        total += 1
    h, c, _ = separation(np.sum(columns, axis=0), lever, levels)
    upper = int((c >= SEPARATION**2).sum())
    if naive is None or not naive[0] <= best[0][0] <= upper:
        raise ArithmeticError("Test-cover ordering")
    return dict(tested=total, total=int(c.size), energy=naive[0], detect=detect[0][0],
                optimal=best[0][0], full=upper, detectable=int((h >= SEPARATION**2).sum()),
                selected=list(best[1]))


def competing(policy, row, scale):
    """Audit the current short list using all eligible unresolved same-region sites.

    This is evaluated only after dispatch is finished. No signal is attributed
    to a disconnected region. One source is compared at a time to bound RAM.
    """
    topo = components()
    field = policy.field
    proposal = field.proposal
    obs = proposal.obs
    ref = proposal.reference if hasattr(proposal, "reference") else proposal.ref
    ids, lag, grade = obs[:3]
    live = policy.selector.live
    if not live[ids].all():
        raise ValueError("Receiver not observed")
    eligible = ~live
    excluded = [i for i,c in policy.mobile.items() if c.verdict in ("negative","confirmed")]
    if excluded:
        eligible[excluded] = False
    summaries = []
    for suggestion in row:
        i = int(suggestion["link"])
        if not eligible[i]:
            raise ValueError("Not a currently unverified site")
        group = topo[i]
        r = np.flatnonzero(topo[ids] == group)
        if not len(r):
            raise ValueError("No paid contact for this hypothesis")
        candidates = np.flatnonzero(eligible & (topo == group))
        other = candidates[candidates != i]
        one, leverage = signatures(ref, [i], ids[r], lag[r], grade[r], scale)
        unit = one.ravel()
        signal = amplitudes(leverage, LEVELS)[:, 0]
        null = (unit @ unit) * signal**2
        nearest = null.copy()
        rival = np.full(len(LEVELS), -1, dtype=int)
        for start in range(0, len(other), 48):
            sites = other[start:start+48]
            y, lev = signatures(ref, sites, ids[r], lag[r], grade[r], scale)
            flat = y.reshape(len(sites), -1)
            energy = np.einsum("ij,ij->i", flat, flat)
            dots = np.maximum(0., signal[:, None] * (flat @ unit))
            fit = np.minimum(amplitudes(lev, [100]), dots/np.maximum(1.e-240, energy))
            v = np.maximum(0., null[:, None] - fit*(2.*dots-fit*energy))
            best = np.argmin(v, axis=1)
            opt = v[np.arange(len(signal)), best]
            rival = np.where(opt < nearest - 1.e-14, sites[best], rival)
            nearest = np.minimum(opt, nearest)
        summaries.append(dict(link=i, alternatives=len(other), paidRows=len(r),
                            healthySigma=np.sqrt(null).round(5).tolist(),
                            nearestSigma=np.sqrt(nearest).round(5).tolist(), competitor=rival.tolist()))
    return dict(level=list(LEVELS), nominalCut=SEPARATION, scope="isolated-hypotheses-only",
                gainMarginalized=False, candidates=summaries)
