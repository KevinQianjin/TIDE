"""Prepare a public linearized supply operator. No cases or ML labels.
Development CPython with SciPy; execution uses an unpacked sparse LDL' in C.
"""

from pathlib import Path
import sys
import json
import numpy as np
from scipy.sparse import coo_matrix, diags, tril
from scipy.sparse.linalg import splu

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from common import DATA, ROOT
from graph_ops import solve
from city_map import arrays
from city_water import Grid


def build():
    d = arrays("supply")
    zero = np.zeros(len(d["a"]))
    with Grid((zero, d["mid"], [100.0], None)) as grid:
        meta, _, q, _ = grid.solve(15, zero)
        feeds = grid.get(grid.inlets, 8, True)

    def tangent(q, length, diameter, c, regularise):
        # Hazen-Williams derivative with respect to L/s; use a positive
        # secant neighbourhood to stabilise low-velocity links near reversal.
        gradient = 10.67 * length * 1.852 * ((np.abs(q) + regularise) / 1000.0) ** 0.852
        return (c**1.852 * diameter**4.871) * 1000.0 / gradient

    conduct = tangent(q.astype(float), d["length"], d["diameter"] * 0.001, 120.0, 1.8)
    anchor = tangent(feeds, 100.0, 0.9, 130.0, 1.8)
    n = len(d["node"])
    a, b = d["a"], d["b"]
    weight = np.bincount(d["feed"], weights=anchor, minlength=n)
    lap = coo_matrix(
        (np.r_[conduct, conduct, -conduct, -conduct], (np.r_[a, b, a, b], np.r_[a, b, b, a])),
        shape=(n, n),
    ).tocsc()
    lap = (lap + diags(weight)).tocsc()
    f = splu(
        lap,
        permc_spec="MMD_AT_PLUS_A",
        diag_pivot_thresh=0,
        options={"SymmetricMode": True, "Equil": False},
    )
    assert np.array_equal(f.perm_r, f.perm_c)
    p = f.perm_r.copy()
    order = np.argsort(p)
    mat = tril(f.L, k=-1, format="csc")
    inv = 1.0 / f.U.diagonal()
    assert np.min(inv) > 0
    model = dict(
        order=order,
        perm=p,
        idx=mat.indices.astype("i4"),
        ptr=mat.indptr.astype("i4"),
        value=mat.data.copy(),
        diagonal=inv,
        conduct=conduct,
        anchor=anchor,
        nominal=q,
    )
    rhs = np.random.default_rng(1284).normal(size=(n, 8))
    ref = f.solve(rhs)
    result = solve(rhs, model)
    discrepancy = np.max(np.abs(result - ref))
    residual = np.max(np.abs(lap @ result - rhs))
    print(discrepancy, residual, mat.nnz, flush=True)
    np.testing.assert_allclose(result, ref, rtol=2e-7, atol=1e-6)
    assert residual < 1e-4
    np.savez_compressed(DATA / "adaptive/water-operator.npz", **model)
    (ROOT / "reports/adaptive/pressure-operator.json").write_text(
        json.dumps(
            dict(
                nodes=n,
                offDiagonal=mat.nnz,
                solver="public EPANET healthy background, Hazen-Williams tangent",
                error=float(discrepancy),
                residual=float(residual),
                checks=rhs.shape[1],
                feedCount=int(len(feeds)),
            ),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    build()
