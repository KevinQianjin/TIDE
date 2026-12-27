"""Independent finite-volume solve against the installed response operators."""

import sys
from pathlib import Path
import json
import argparse
import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import spsolve

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from common import ROOT  # noqa: E402
from six_field import wet, clean, restrictions, witness  # noqa: E402


def audit():
    p = wet()
    a, b, g = p["a"], p["b"], p["conduct"]
    n = len(p["drive"])
    m = len(a)
    i = np.arange(m)
    incidence = coo_matrix(
        (np.r_[np.ones(m), -np.ones(m)], (np.tile(i, 2), np.r_[a, b])), shape=(m, n)
    ).tocsr()
    rng = np.random.default_rng(16472977)
    results = []
    for count in (0, 1, 2, 12, 48, 96):
        rows = np.sort(rng.choice(m, 16384, replace=False))
        sites = rng.choice(m, count, replace=False)
        sites[: count // 2] = rows[: count // 2]
        sites = np.unique(sites)
        levels = rng.integers(1, 101, size=len(sites))
        if len(sites):
            levels[-1] = 100
        h = clean(rows)
        demand = incidence.T @ (g[:, None] * (incidence @ h)) + p["reserve"][:, None] * h
        outside = np.ones(n, bool)
        outside[a[rows]] = outside[b[rows]] = False
        leak = float(np.max(abs(demand[outside])))
        from six_field import polarities

        targets, signs = polarities(rows, p)
        unbounded = np.zeros(n)
        unbounded[targets] = signs * p["drive"][targets]
        original = spsolve(
            (incidence.T @ diags(g) @ incidence + diags(p["reserve"])).tocsc(), unbounded
        )
        group = p["component"]
        limits = np.ones(int(group.max()) + 1)
        np.maximum.at(limits, group, np.abs(original) / 1.2)
        expected_load = (unbounded / limits[group])[:, None] * np.array([1.0, -1.0, 1.0])
        np.testing.assert_allclose(h[:, 0], original / limits[group], rtol=1e-8, atol=1e-9)
        assert np.max(np.abs(demand) - p["drive"][:, None]) < 1.0e-8
        np.testing.assert_allclose(
            demand,
            expected_load,
            rtol=2.0e-6,
            atol=1e-8,
        )
        assert leak < 1.0e-8 and np.max(abs(h)) <= 1.200001
        change = restrictions(h, sites, levels, rows)
        updated = g.copy()
        updated[sites] *= 1.0 - levels / 100.0
        lhs = incidence.T @ diags(updated) @ incidence + diags(p["reserve"])
        # Balance of the same public wet reference before and after
        # attenuation. Boundary inputs and the set of actuators are fixed.
        rhs = demand + incidence.T @ ((g - updated)[:, None] * p["datum"])
        x = spsolve(lhs.tocsc(), rhs)
        balance = float(np.max(abs(lhs @ x - rhs)))
        assert balance < 1.0e-8
        dh = x - h
        flow = 1000.0 * (
            updated[:, None] * (incidence @ x + p["datum"])
            - g[:, None] * (incidence @ h + p["datum"])
        )
        expected = np.stack([0.5 * (dh[a[rows]] + dh[b[rows]]), flow[rows]], axis=-1)
        error = np.max(abs(change - expected), axis=(0, 1))
        assert error[0] < 1.0e-8 and error[1] < 1.0e-5
        results.append(
            dict(
                count=len(sites),
                balance=balance,
                passive=leak,
                headBound=float(np.max(np.abs(h))),
                driveExcess=float(np.max(np.abs(demand) - p["drive"][:, None])),
                head=float(error[0]),
                flow=float(error[1]),
            )
        )
    ptr, src, data, lever = witness()
    count = 0
    peak = 0.0
    for j in rng.choice(len(src), 40, replace=False):
        i = int(src[j])
        meter = int(np.searchsorted(ptr, j, side="right") - 1)
        f = float(rng.uniform(0.01, 1.0))
        head = clean([meter])
        signal = restrictions(head, [i], [100 * f], [meter])[0] / p["noise"][meter]
        inferred = (
            (head[a[i]] - head[b[i]] + p["datum"][i])[:, None] * f / (1.0 - f * lever[i]) * data[j]
        )
        peak = max(peak, float(np.max(abs(signal - inferred))))
        assert np.allclose(signal, inferred, atol=1.0e-4, rtol=1.0e-5)
        count += 1
    return dict(trials=results, templates=count, peakTemplateError=peak)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--store", action="store_true")
    args = parser.parse_args()
    result = audit()
    print(result)
    if args.store:
        (ROOT / "reports/autonomy/independent-field.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf8"
        )
