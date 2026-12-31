"""P2. Exact coverage limits on public, small hydraulic components.

No challenge draws, incident locations, operational changes or new readings.
Nominal contrasts intentionally omit gain drift and simultaneous incidents.
The all-row comparator is a relaxation. The half-budget designs are NOT
permitted to change either the V6 panel or the original commissioning field.
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from nine_topology import ROOT, public, check
from nine_contrast import signatures, amplitudes, separation, test_cover, LEVELS, SEPARATION
from seven_inverse import components
from six_field import clean, restrictions, wet
from eight_physics import operator
from field_match import innovations
import json
import numpy as np
from math import comb


def controls(rng):
    worst = 0.
    total = 0
    for q in range(2, 9):
        samples = rng.standard_normal((q, 12))
        samples[0] = 0.
        samples[-1] = samples[1] * .12
        lev = rng.uniform(0., .99, q)
        gram = samples @ samples.T
        h, margin, _ = separation(gram, lev)
        for l, amp in enumerate(amplitudes(lev, LEVELS)):
            for i in range(q):
                y = samples[i] * amp[i]
                best = float(y @ y)
                for j, x in enumerate(samples):
                    if i == j or x @ x == 0.:
                        continue
                    # Scalar constrained least squares solved independently.
                    t = np.linalg.lstsq(x[:, None], y, rcond=None)[0].item()
                    residual = y - max(0., min(1./(1.-lev[j]), t))*x
                    best = min(best, float(residual @ residual))
                worst = max(worst, abs(margin[l, i] - best) / (1. + best))
                total += 1
        check(np.all(margin <= h + 1.e-10), "Separation cannot exceed signal")
    check(worst < 1.e-8, "Continuous rival fit")
    return total, worst


def study():
    rng = np.random.default_rng(907283)
    pairs = public()["pairs"]
    station = np.empty(pairs.size, dtype=int)
    station[pairs] = np.arange(len(pairs))[:,None]
    g = components()
    model = operator()
    counts = np.bincount(g)
    clusters = rng.choice(np.flatnonzero((counts >= 7) & (counts <= 14)), 144, replace=False)
    tests, worst = controls(rng)
    design = []
    for c in clusters:
        i = np.flatnonzero(g == c)[0]
        member = rng.permutation(model.edge[model.begin[i]:model.begin[i]+model.size[i]])
        k = min(6, len(member)//2)
        design.append((np.sort(member[k:]), np.sort(member[:k])))
    panel = np.sort(np.concatenate([r for _, r in design]))
    ref = clean(panel)
    drift_error = 0.
    checks = 0
    curves = []
    totals = []
    for scale in (1., 1.5, 2.):
        # Same grades and clock lags at every noise setting.
        rng = np.random.default_rng(90813756)
        result = {k:0 for k in ("tested","total","energy","detect","optimal","full","detectable")}
        detected = np.zeros(len(LEVELS), dtype=int)
        identified = detected.copy()
        for num, (sites, rows) in enumerate(design):
            lag = rng.choice([0,1,2], len(rows), p=[177/256,61/256,18/256])
            grade = (58 + rng.integers(256, size=len(rows))*43//256)/100.
            y, lev = signatures(ref, sites, rows, lag, grade, scale)
            # Pair the two response channels of each row. Group co-located rows
            # by the public survey station so selection cannot split a station.
            by_row = np.einsum("irc,jrc->rij", y, y)
            ids = station[rows]
            grouped = np.array([by_row[ids == v].sum(axis=0) for v in np.unique(ids)])
            limit = (len(grouped)+1)//2
            summary = test_cover(grouped, lev, limit)
            check(summary["tested"] == comb(len(grouped), limit), "Exhaustive device selection")
            for k in result:
                result[k] += summary[k]
            a, b, _ = separation(grouped.sum(axis=0), lev)
            detected += (a >= SEPARATION**2).sum(axis=1)
            identified += (b >= SEPARATION**2).sum(axis=1)
            if num < 5:
                level = LEVELS[(num + int(2*scale)) % len(LEVELS)]
                raw = restrictions(ref, [sites[0]], [level], rows)
                buf = raw[np.arange(len(rows))[:,None], np.maximum(0,np.arange(3)-lag[:,None])]
                expected = np.einsum("rij,rjc->ric", innovations()[0][lag],
                                     buf/wet()["noise"][rows,None,:]) * grade[:,None,None] / scale
                pred = amplitudes(lev, [level])[0,0]*y[0]
                drift_error = max(drift_error, float(np.max(abs(pred-expected.reshape(len(rows),6)) /
                                                           (1.+abs(expected.reshape(len(rows),6))))))
                checks += 1
        check(result["full"]==sum(identified) and result["detectable"]==sum(detected), "Counts")
        totals.append(dict(scale=scale, **result))
        curves.append(dict(scale=scale, direct=detected.tolist(), unique=identified.tolist(),
                           sites=result["total"]//len(LEVELS)))
    check(drift_error < 1.e-5, "Analytic transfer mismatch")
    return dict(schema=1, tests=tests, worstFit=worst, fixedControls=checks, worstHydraulic=drift_error,
                groups=len(design), levels=LEVELS, margin=SEPARATION, exposure=curves, exact=totals,
                setting="Small components, exact half-device subset after a fixed field. "
                "Nominal, single incident vs unknown rival severity. No measured accuracy or new inspections.")


if __name__ == "__main__":
    doc = study()
    path = ROOT/"reports/v9/contrast.json"
    path.write_text(json.dumps(doc, indent=2)+"\n", encoding="utf8")
    print(doc)
