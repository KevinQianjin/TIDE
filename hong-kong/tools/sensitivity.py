"""Secondary signal audit on the public drain operator, independent of trials.

The failed station (both links) is silent. To expose the scale of the
remaining field signal, use every other link with no lag and grade 100 at
nominal noise. This is an optimistic reference instrument, not a classifier,
a real measurement, an accuracy bound or an additional acquisition mode.
"""

from pathlib import Path
import argparse
import json
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
from receipts import digest, require  # noqa: E402
from city_map import arrays  # noqa: E402
from model_field import public_data, response, EPOCHS  # noqa: E402

BASE = ROOT / "reports" / "selection"
LEVELS = (1, 4, 10, 50)
SAMPLE = 3972818


def station_map():
    pairs = arrays("drain_survey")["pairs"]
    n = len(public_data("drain")["a"])
    edges = pairs.ravel()
    good = edges >= 0
    require(np.array_equal(np.sort(edges[good]), np.arange(n)))
    station = np.empty(n, np.int32)
    station[edges[good]] = np.repeat(np.arange(len(pairs)), 2)[good]
    return station


def whitening():
    # Null covariance of the three times in model_instrument.field_packet.
    # The two observed quantities have independent noises. The 2.6% gain term
    # vanishes under the zero-response null. Work before rounding and clipping.
    t = np.arange(3)
    dev = 1 + 0.08 * t
    C = (0.42**2 + 0.21**2 * np.outer(t, t) + 0.77**2 * np.eye(3)) * np.outer(dev, dev)
    return np.linalg.inv(np.linalg.cholesky(C))


def direct(i, level, station):
    d = public_data("drain")
    ids = np.flatnonzero(station != station[i])
    effect = response("drain", [i], [level], ids) / d["noise"][ids, None, :]
    z = whitening() @ effect
    return float(np.sqrt((z * z).sum()))


def compute(block, limit=None):
    # SciPy is only required for the full developer rebuild.
    import scipy.sparse as sp

    d = public_data("drain")
    a, b, q, g, dt = d["a"], d["b"], d["discharge"], d["conduct"], d["step"]
    n, m = len(dt), len(a)
    sites = np.arange(m)
    station = station_map()
    rows, cols = np.tile(sites, 2), np.r_[a, b]
    B = sp.csr_matrix((np.r_[np.ones(m), -np.ones(m)], (rows, cols)), (m, n))
    average = sp.csr_matrix((np.full(2 * m, 0.5), (rows, cols)), (m, n))
    D = B.multiply(dt).tocsr()
    transition = (sp.eye(n, format="csr") - B.T @ sp.diags(g) @ D).tocsr()
    head = average.multiply(1.0 / d["noise"][:, 0, None]).T.tocsr()
    flow = B.multiply((-1000 * g / d["noise"][:, 1])[:, None]).T.tocsr()
    W = whitening()
    # The equations in model_field evolve one hypothetical source per row.
    # No response cut-off or half precision cross-link table is used.
    if limit is not None:
        sites = np.sort(np.random.default_rng(384).choice(m, limit, replace=False))
    values = np.zeros((len(LEVELS), len(sites)))
    for left in range(0, len(sites), block):
        src = sites[left : left + block]
        k = len(src)
        j = np.arange(k)
        inject = D[src, :]
        which = station[src]
        for r, level in enumerate(LEVELS):
            h = sp.csr_matrix((k, n))
            tick = 0
            frames = []
            for t, end in enumerate(EPOCHS):
                while tick < end:
                    previous = h
                    diff = h[j, a[src]].A1 - h[j, b[src]].A1
                    changed = (level / 100.0) * (q[src, t] + g[src] * diff)
                    h = previous @ transition + inject.multiply(changed[:, None])
                    tick += 1
                # At the source the flow also contains changed, but the
                # source and its paired link are both excluded below.
                frames.append((h @ head, previous @ flow))
                for channel in range(2):
                    effect = frames[t][channel] * W[t, t]
                    for u in range(t):
                        effect += frames[u][channel] * W[t, u]
                    coo = effect.tocoo()
                    keep = which[coo.row] != station[coo.col]
                    values[r, left : left + k] += np.bincount(
                        coo.row[keep], weights=coo.data[keep] ** 2, minlength=k
                    )
        if left % (block * 16) == 0:
            print("Simulated", min(left + k, len(sites)), "of", len(sites), "drain links", flush=True)
    return sites, np.sqrt(values)


def stats(scores):
    return {
        str(level): dict(
            median=round(float(np.median(x)), 5),
            p90=round(float(np.quantile(x, 0.9)), 5),
            below1=int((x < 1).sum()),
            below3=int((x < 3).sum()),
            atLeast5=int((x >= 5).sum()),
        )
        for level, x in zip(LEVELS, scores, strict=True)
    }


def controls(sites, values, repeats):
    station = station_map()
    rng = np.random.default_rng(SAMPLE)
    require(values.shape == (len(LEVELS), len(sites)))
    require(np.isfinite(values).all() and np.all(values >= 0))
    for r, level in enumerate(LEVELS):
        chosen = np.r_[np.argmax(values[r]), rng.choice(len(sites), repeats, replace=False)]
        for j in chosen:
            expect = direct(int(sites[j]), level, station)
            require(
                np.isclose(expect, values[r, j], rtol=2e-6, atol=1e-7), "Direct response disagreement"
            )
    print("Direct hydraulic cross-checks", (1 + repeats) * len(LEVELS), flush=True)


def summary(path, values):
    files = [
        Path(__file__).resolve(),
        ROOT / "app" / "model_instrument.py",
        ROOT / "app" / "model_field.py",
    ]
    return dict(
        meaning="Nominal whitened response norm from all other stations, without delay, quantisation or the observation cap. Synthetic single blockage at each link. No observed labels or test scores.",
        links=values.shape[1],
        levels=list(LEVELS),
        noise=1,
        grade=100,
        excluded="both links of silent station",
        file=digest(path.read_bytes()),
        methods={p.relative_to(ROOT).as_posix(): digest(p.read_bytes()) for p in files},
        statistics=stats(values),
    )


def check():
    path = BASE / "sensitivity.npz"
    with np.load(path, allow_pickle=False) as f:
        values = f["scores"]
    info = json.loads((BASE / "sensitivity.json").read_bytes())
    require(summary(path, values) == info, "Reference signal totals")
    sites = np.arange(len(station_map()))
    controls(sites, values, 1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--block", type=int, default=2048)
    p.add_argument("--pilot", action="store_true", help="Run a 512-link sample with no files written")
    p.add_argument(
        "--write", action="store_true", help="Write the release evidence instead of scratch results"
    )
    p.add_argument(
        "--check", action="store_true", help="Check the included summary and sample with NumPy only"
    )
    args = p.parse_args()
    if args.check:
        check()
        return
    sites, scores = compute(args.block, 512 if args.pilot else None)
    controls(sites, scores, 2 if args.pilot else 12)
    print(stats(scores))
    if args.pilot:
        return
    dest = BASE if args.write else ROOT / ".work"
    dest.mkdir(exist_ok=True)
    path = dest / "sensitivity.npz"
    report = dest / "sensitivity.json"
    require(dest.resolve().is_relative_to(ROOT) and not path.is_symlink() and not report.is_symlink())
    # Keep full precision for reproducible threshold counts.
    np.savez_compressed(path, scores=scores)
    report.write_text(
        json.dumps(summary(path, scores), indent=2) + "\n", encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    main()
