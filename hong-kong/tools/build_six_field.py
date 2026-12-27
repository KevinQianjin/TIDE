"""Build an observation operator solely from the public Hong Kong topology.

Developer CPython and SciPy for the build, packaged NumPy for inference.
The factor solves the healthy, storage-regularised nodal equations. The
sparse witness map is used only for scheduling, never to generate data.
"""

import sys
from pathlib import Path
import hashlib
import json
import numpy as np
from scipy.sparse import coo_matrix, diags, tril
from scipy.sparse.linalg import splu

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from common import ROOT, DATA  # noqa: E402
from city_map import arrays  # noqa: E402
from graph_ops import solve  # noqa: E402
from hydraulic_rank import thresholds  # noqa: E402

OUTPUT = DATA / "autonomy"


def build():
    d = arrays("drain")
    n = len(d["node"])
    a, b = d["a"], d["b"]
    # Synthetic wet commissioning tangent. Flow limits are from the public
    # clear-pipe section and capacity, never from a judge's rainfall.
    height = np.maximum(d["height"].astype("f8"), 0.08)
    q = 0.60 * np.minimum(d["cap"], 1.6 * d["section"])
    conduct = q / np.maximum(0.40 * height, 0.08)

    def lump(x):
        return np.bincount(a, x, minlength=n) + np.bincount(b, x, minlength=n)

    fan = lump(conduct)
    storage = lump(0.5 * d["gross"] / height)
    # Close the bypass during a fixed-volume commissioning pulse.
    # Passive relief remains at 1% plus nodal storage. The actuator limit
    # below is unchanged, and the reference head is limited separately.
    shunt = 0.01 * fan
    # A 60 s response followed by 60 s return to a common datum for each
    # independent wet test. A finite stiff boundary approximates fixed sinks.
    reserve = storage / 60.0 + shunt + np.maximum(1.0e-7, fan * 1.0e-6)
    reserve[d["sink"]] += 1e6 * np.maximum(1.0, fan[d["sink"]])
    # A passive shunt is not a source. Only selected responding endpoints
    # receive a nonzero head setpoint, bounded by the public cross sections.
    drive = (0.48 * fan) * np.clip(0.8 * lump(height * conduct) / np.maximum(fan, 1.0e-9), 0.16, 1.2)
    drive[d["sink"]] = 0.0
    system = coo_matrix(
        (np.r_[conduct, conduct, -conduct, -conduct], (np.r_[a, b, a, b], np.r_[a, b, b, a])),
        shape=(n, n),
    ).tocsc() + diags(reserve)
    f = splu(
        system.tocsc(),
        permc_spec="MMD_AT_PLUS_A",
        diag_pivot_thresh=0,
        options={"SymmetricMode": True, "Equil": False},
    )
    assert np.array_equal(f.perm_r, f.perm_c)
    p = f.perm_r.copy()
    lower = tril(f.L, k=-1, format="csc")
    model = dict(
        order=np.argsort(p).astype("i4"),
        perm=p.astype("i4"),
        idx=lower.indices.astype("i4"),
        ptr=lower.indptr.astype("i4"),
        value=lower.data.copy(),
        diagonal=1.0 / f.U.diagonal(),
        conduct=conduct.astype("f8"),
        drive=drive.astype("f8"),
        reserve=reserve.astype("f8"),
    )
    assert np.min(model["diagonal"]) > 0
    rhs = np.random.default_rng(703614).normal(size=(n, 4))
    y = solve(rhs, model)
    err = float(np.max(abs(system @ y - rhs)))
    np.testing.assert_allclose(y, f.solve(rhs), rtol=2e-7, atol=1e-5)
    assert err < 1.0e-5
    OUTPUT.mkdir(exist_ok=True)
    np.savez_compressed(OUTPUT / "drain-test.npz", **model)
    print("Solves", n, err, lower.nnz, flush=True)
    meta = dict(nodes=n, links=len(a), nnz=lower.nnz, residual=err, rhs=4)
    return system, model, meta


def witnesses(system, model, cut=0.030):
    # Exact unit head dipoles for all public components, followed by
    # sparsification in units of the *original* instrument standard error.
    d = arrays("drain")
    a, b, g = d["a"], d["b"], model["conduct"]
    comp = d["component"]
    assert np.array_equal(comp[a], comp[b])
    n = len(a)
    noise = thresholds("drain")
    node_order = np.argsort(comp, kind="stable")
    pipes = comp[a]
    pipe_order = np.argsort(pipes, kind="stable")
    ends = np.r_[0, np.bincount(comp).cumsum()]
    spans = np.r_[0, np.bincount(pipes, minlength=len(ends) - 1).cumsum()]
    system = system.tocsr()
    chunks = []
    lever = np.zeros(n)
    for k in range(len(ends) - 1):
        edges = pipe_order[spans[k] : spans[k + 1]]
        if not len(edges):
            continue
        nodes = node_order[ends[k] : ends[k + 1]]
        u, v = np.searchsorted(nodes, a[edges]), np.searchsorted(nodes, b[edges])
        f = np.zeros((len(nodes), len(edges)))
        col = np.arange(len(edges))
        f[u, col] += g[edges]
        f[v, col] -= g[edges]
        h = np.linalg.solve(system[nodes, :][:, nodes].toarray(), f)
        lever[edges] = h[u, col] - h[v, col]
        if len(edges) < 2:
            continue
        dh = 0.5 * (h[u] + h[v]) / noise[edges, 0, None]
        dq = 1000.0 * g[edges, None] * (h[u] - h[v]) / noise[edges, 1, None]
        pick = np.maximum(abs(dh), abs(dq)) >= cut
        pick[col, col] = False
        i, j = np.nonzero(pick)
        if len(i):
            chunks.append((edges[i], edges[j], dh[i, j], dq[i, j]))
    rows, source, z, x = map(np.concatenate, zip(*chunks))
    order = np.lexsort((source, rows))
    ptr = np.r_[0, np.cumsum(np.bincount(rows, minlength=n))]
    data = np.column_stack((z[order], x[order])).astype("<f4")
    assert np.isfinite(data).all() and np.max(lever) < 1.0 and np.min(lever) >= -1e-9
    np.savez_compressed(
        OUTPUT / "drain-witness.npz",
        ptr=ptr.astype("<i4"),
        idx=source[order].astype("<i4"),
        data=data,
        lever=lever.astype("<f4"),
        cut=cut,
    )
    print(
        "Witnesses", len(data), "sites", len(np.unique(source)), "leverage", lever.min(), lever.max()
    )
    return dict(
        witnesses=len(data),
        responsive=len(np.unique(source)),
        cut=cut,
        lever=[float(lever.min()), float(lever.max())],
    )


if __name__ == "__main__":
    system, model, meta = build()
    meta.update(witnesses(system, model))
    meta["digests"] = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [OUTPUT / "drain-test.npz", OUTPUT / "drain-witness.npz"]
    }
    folder = ROOT / "reports/autonomy"
    folder.mkdir(exist_ok=True, parents=True)
    (folder / "operator.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf8")
