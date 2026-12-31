"""Build the public, sparsified, cross-link response map for the drainage probe.

Developer utility only. No incidents, benchmark seeds, traces, or device masks.
The package consumes only the compact NumPy map, without SciPy.
"""

from pathlib import Path
import argparse
import sys
import hashlib
import json
import scipy
import scipy.sparse as sp
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
from model_field import EPOCHS, public_data, response  # noqa: E402


def impulse(anchor, block, cutoff):
    d = public_data("drain")
    a, b, g, q, dt = d["a"], d["b"], d["conduct"], d["discharge"], d["step"]
    n, m = len(dt), len(a)
    ix = np.arange(m)
    B = sp.csr_matrix((np.r_[np.ones(m), -np.ones(m)], (np.tile(ix, 2), np.r_[a, b])), (m, n))
    D = B.multiply(dt).tocsr()
    step = (sp.eye(n, format="csr") - B.T @ sp.diags(g) @ D).tocsr()
    gate = (abs(B).multiply((0.5 / d["noise"][:, 0])[:, None])).T.tocsr()
    pipe = B.multiply((-1000 * g / d["noise"][:, 1])[:, None]).T.tocsr()
    records = []
    for left in range(0, m, block):
        src = ix[left : left + block]
        k = len(src)
        y = np.arange(k)
        h = sp.csr_matrix((k, n))
        inj = D[src, :]
        frames = []
        tick = 0
        for j, end in enumerate(EPOCHS):
            while tick < end:
                prev = h
                # Relative to the nominal step matrix, restriction at i
                # cancels F times nominal transfer on that edge.
                diff = h[y, a[src]].A1 - h[y, b[src]].A1
                change = anchor * (q[src, j] + g[src] * diff)
                h = h @ step + inj.multiply(change[:, None])
                h.data[np.abs(h.data) < 1.0e-11] = 0.0
                h.eliminate_zeros()
                tick += 1
            frames.extend([h @ gate, prev @ pipe])
        keep = abs(frames[0])
        for f in frames[1:]:
            keep = keep.maximum(abs(f))
        keep = keep.tocoo()
        ok = (keep.data >= cutoff) & (src[keep.row] != keep.col)
        r, c = keep.row[ok], keep.col[ok]
        v = np.column_stack([f.tocsr()[r, c].A1 for f in frames]) if len(r) else np.empty((0, 6))
        records.append((src[r], c, v))
        if left % (block * 4) == 0:
            print(left, m, len(r), int(h.nnz), round(np.max(abs(v), initial=0.0), 2), flush=True)
    src, sensor, x = map(np.concatenate, zip(*records))
    order = np.lexsort((src, sensor))
    ptr = np.r_[0, np.cumsum(np.bincount(sensor, minlength=m))]
    values = x[order].reshape(-1, 3, 2).astype("<f2")
    if not np.isfinite(values).all():
        raise ValueError("Overflow")
    return dict(
        ptr=ptr.astype("<i4"),
        idx=src[order].astype("<i4"),
        values=values,
        anchor=float(anchor),
        cutoff=float(cutoff),
    )


def verify(tbl, ntests):
    d = public_data("drain")
    n = len(d["a"])
    ids = np.arange(n)
    source = tbl["idx"]
    sensor = np.repeat(ids, np.diff(tbl["ptr"]))
    sites = np.random.default_rng(39456105).choice(ids, ntests, replace=False)
    maximum = 0.0
    pairs = 0
    for i in sites:
        exact = response("drain", [int(i)], [tbl["anchor"] * 100], ids) / d["noise"][:, None, :]
        exact[i] = 0.0
        ok = source == i
        want = sensor[ok]
        approx = tbl["values"][ok].astype(float)
        pairs += len(want)
        err = np.abs(exact[want] - approx) / np.maximum(0.001, np.abs(exact[want]))
        maximum = max(maximum, float(err.max(initial=0.0)))
        if not np.allclose(exact[want], approx, rtol=0.00051, atol=1e-5):
            raise ValueError("Cross-link mismatch")
        exact[want] = 0.0
        if np.max(np.abs(exact)) > tbl["cutoff"] + 1e-5:
            raise ValueError("Missing witness")
    return dict(sources=len(sites), pairs=pairs, maxRelative=maximum)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--anchor", type=float, default=0.73)
    p.add_argument("--block", type=int, default=4096)
    p.add_argument("--cutoff", type=float, default=0.12)
    p.add_argument("--test", type=int, default=96)
    p.add_argument("--install", action="store_true")
    args = p.parse_args()
    out = ROOT / ("data/adaptive" if args.install else ".work")
    out.mkdir(parents=True, exist_ok=True)
    table = impulse(args.anchor, args.block, args.cutoff)
    stats = verify(table, args.test)
    path = out / "drain-transfer.npz"
    np.savez_compressed(path, **table)
    files = [
        path,
        Path(__file__).resolve(),
        ROOT / "app/model_field.py",
        ROOT / "app/hydraulic_rank.py",
        ROOT / "app/rating_rank.py",
    ]
    meta = dict(
        anchor=args.anchor,
        cutoff=args.cutoff,
        scipy=scipy.__version__,
        numpy=np.__version__,
        pairs=len(table["idx"]),
        sources=len(np.unique(table["idx"])),
        sensors=int((np.diff(table["ptr"]) > 0).sum()),
        length=path.stat().st_size,
        checked=stats,
        files={
            f.relative_to(ROOT).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in files
        },
    )
    print(meta, flush=True)
    if args.install:
        (ROOT / "reports/selection/transfer.json").write_text(
            json.dumps(meta, indent=2) + "\n", encoding="utf8", newline="\n"
        )


if __name__ == "__main__":
    main()
