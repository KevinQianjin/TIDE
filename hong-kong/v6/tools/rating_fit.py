"""Train a drain reranker, then select a blend by non-held-out top-24 hits."""

import argparse
import hashlib
import sys
import json
import time
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "tools")]
from rating_rank import proposals, predict  # noqa: E402
from hydraulic_rank import rank, COVERAGES  # noqa: E402
from train_graph import input_row  # noqa: E402
import transfer_set  # noqa: E402
import sparse_library  # noqa: E402

MODE = "drain"
ROOT_R = ROOT / ".run/rating"
SEED = 19089623


def source(split, j):
    return sparse_library.read(MODE, split, j) if split == "fit" else transfer_set.read(MODE, split, j)


def collect(split, j):
    r = source(split, j)
    for k, c in enumerate(COVERAGES):
        fname = ROOT_R / f"{split}-{j}-{c}.npz"
        if fname.exists():
            continue
        o = (0, 10, 20, 30)[(j + k) % 4] if split == "fit" else 20
        y = input_row(
            MODE,
            r,
            c,
            o,
            SEED + 1000 * j + 17 * k + 200000 * (split == "fit"),
            rotate=split == "fit" and j % 3 == 1,
        )
        g = rank(MODE, y)
        ids, x = proposals(y, g)
        labels = np.isin(ids, r["ids"])
        p = fname.with_suffix(".tmp")
        with p.open("wb") as f:
            np.savez_compressed(f, features=x, labels=labels, ids=ids)
        p.replace(fname)


def read_set(split):
    for j in range(96 if split == "fit" else 64):
        for c in COVERAGES:
            with np.load(ROOT_R / f"{split}-{j}-{c}.npz", allow_pickle=False) as f:
                yield c, f["features"], f["labels"]


def export(model):
    data = {k: [] for k in ("left", "right", "feature", "limit", "value")}
    indices = []
    count = 0
    for (pred,) in model._predictors:
        x = pred.nodes
        indices.append(count)
        assert int(x["depth"].max()) < 9 and not np.any(x["is_categorical"])
        for k in ("left", "right"):
            data[k].extend((x[k].astype(int) + count).tolist())
        for k, v in [("feature", "feature_idx"), ("limit", "num_threshold"), ("value", "value")]:
            data[k].extend(x[v].tolist())
        count += len(x)
    result = {k: np.array(v, "f8" if k in ("limit", "value") else "i4") for k, v in data.items()}
    result.update(
        base=np.array(model._baseline_prediction.item()),
        width=np.array(model.n_features_in_),
        roots=np.array(indices, dtype="i4"),
    )
    return result


def fit(opt):
    import sklearn
    from sklearn.ensemble import HistGradientBoostingClassifier

    t = time.perf_counter()
    X, y = zip(*[(x, v) for c, x, v in read_set("fit")])
    x = np.concatenate(X)
    labels = np.concatenate(y).astype("i4")
    clf = HistGradientBoostingClassifier(
        max_iter=100,
        max_leaf_nodes=22,
        max_depth=6,
        learning_rate=0.08,
        min_samples_leaf=40,
        l2_regularization=1.4,
        early_stopping=False,
        random_state=SEED,
    )
    clf.fit(x, labels)
    weights = export(clf)
    err = 0.0
    blends = (0, 0.25, 0.5, 0.75, 1.0)
    counts = {str(c): np.zeros(len(blends), int) for c in COVERAGES}
    for c, f, v in read_set("calibrate"):
        y = predict(f, weights)
        err = max(err, float(np.abs(clf.decision_function(f) - y).max()))
        for k, w in enumerate(blends):
            gain = y * w + f[:, 0] * (1.0 - w)
            counts[str(c)][k] += int(v[np.argsort(-gain)[:24]].sum())
    assert err < 1e-8
    bars = np.stack(list(counts.values())).sum(0)
    best = int(bars.argmax())
    weights["blend"] = blends[best]
    folder = ROOT / "data/physics" if opt.reference else ROOT_R
    folder.mkdir(exist_ok=True, parents=True)
    target = folder / "ratings.npz"
    np.savez_compressed(target, **weights)
    stats = dict(
        mode=MODE,
        sklearn=sklearn.__version__,
        fitWorlds=96,
        validationWorlds=64,
        configurations=640,
        rows=len(x),
        positive=int(labels.sum()),
        features=x.shape[1],
        maximumDifference=err,
        seed=SEED,
        elapsed=time.perf_counter() - t,
        blends=blends,
        top24Hits={k: v.tolist() for k, v in counts.items()},
        total=bars.tolist(),
        selected=blends[best],
        sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
    )
    folder = ROOT / "reports/adaptive" if opt.reference else ROOT_R
    (folder / "rating-validation.json").write_text(json.dumps(stats, indent=2, allow_nan=False) + "\n")
    print(stats, flush=True)


def main(opt):
    ROOT_R.mkdir(exist_ok=True, parents=True)
    if opt.worker is not None:
        tasks = [("fit", j) for j in range(96)] + [("calibrate", j) for j in range(64)]
        for n, p in enumerate(tasks[opt.worker :: opt.workers]):
            collect(*p)
            if n % 8 == 0:
                print(n, opt.worker, p, flush=True)
        return

    def run(j):
        subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-X",
                "utf8",
                "-u",
                __file__,
                "--worker",
                str(j),
                "--workers",
                str(opt.workers),
            ],
            cwd=ROOT,
            check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    with ThreadPoolExecutor(opt.workers) as workers:
        list(workers.map(run, range(opt.workers)))
    fit(opt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--worker", type=int)
    parser.add_argument("--reference", action="store_true")
    main(parser.parse_args())
