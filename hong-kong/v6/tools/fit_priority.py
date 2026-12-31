"""Fit a small ranking ensemble for mobile measurements, on local CUDA."""

import argparse
import json
import os
from pathlib import Path
import sys
import time

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from training_runtime import ROOT, acceleration
import numpy as np
from priority_examples import STUDY, SPLITS, MODES, sources
from fused_rank import evaluate
from receipts import digest, require

SEEDS = (5178809, 6190271, 7613407)


def dataset(base, split, workers):
    sizes = []
    x = []
    y = []
    for i in range(workers):
        with np.load(base / f"{split}-{i}.npz", allow_pickle=False) as f:
            x.append(f["features"])
            y.append(f["label"])
            sizes.extend(f["groups"])
    keys, counts, truth = np.asarray(sizes).T
    require(sorted(keys.tolist()) == list(range(SPLITS[split][1])))
    order = np.argsort(np.repeat(keys, counts), kind="stable")
    x = np.vstack(x)[order]
    y = np.concatenate(y)[order]
    require(len(x) == len(y) == counts.sum() and np.isfinite(x).all())
    return x, y, counts[np.argsort(keys)], int(truth.sum())


def grade(score, labels, sizes):
    offset = np.cumsum(sizes) - sizes
    groups = np.repeat(np.arange(len(sizes)), sizes)
    order = np.lexsort((np.arange(len(labels)), -score, groups))
    ranks = np.arange(len(labels)) + 1 - offset[groups]
    found = ranks[labels[order]]
    n = len(found)
    ranked = labels[np.argsort(-score, kind="stable")]
    precision = float(np.mean(np.arange(1, n + 1) / (1 + np.flatnonzero(ranked))))
    return dict(
        exposed=n,
        top1=int((found <= 1).sum()),
        top6=int((found <= 6).sum()),
        top24=int((found <= 24).sum()),
        discount=float(np.mean(1 / np.log2(1 + found))),
        ap=precision,
    )


def merit(stats):
    return (
        stats["ap"]
        + stats["discount"]
        + (0.60 * stats["top6"] + 0.85 * stats["top24"]) / stats["exposed"]
    )


def train(mode, epochs):
    t, card = acceleration()
    t.use_deterministic_algorithms(True)
    t.backends.cuda.matmul.allow_tf32 = False
    base = STUDY / ("priority-" + mode)
    manifest = json.loads((base / "generated.json").read_bytes())
    require(manifest["dependencies"] == sources(mode))
    tick = time.perf_counter()

    def load(split):
        return dataset(base, split, manifest["workers"])

    x, y, sizes, total = load("train")
    u, v, groups, targets = load("validation")
    print(mode, len(x), int(y.sum()), "vs", len(u), int(v.sum()), "training on", card, flush=True)
    center = x.mean(0, dtype="f8").astype("f4")
    scale = (1.0 / np.maximum(x.std(0, dtype="f8"), 0.09)).astype("f4")

    def prepare(f):
        return t.as_tensor(np.clip((f - center) * scale, -7.0, 7.0), device="cuda")

    inputs, dev = prepare(x), prepare(u)
    label = t.as_tensor(y.astype("f4"), device="cuda")
    w = np.sqrt(24.0 / np.maximum(24, np.repeat(sizes, sizes)))
    weight = t.as_tensor((w / w.mean()).astype("f4"), device="cuda")
    nn = t.nn
    layer_indices = (0, 2, 4)

    def snapshot(net):
        params = {}
        for k, i in enumerate(layer_indices):
            params[f"w{k}"] = net[i].weight.detach().cpu().numpy().T.copy()
            params[f"b{k}"] = net[i].bias.detach().cpu().numpy().copy()
        return params

    batch = 4096 if len(y) > 100000 else 768
    reports = []
    saved = []
    predictions = []
    for init_seed in SEEDS:
        seed = init_seed + MODES.index(mode)
        t.manual_seed(seed)
        network = nn.Sequential(
            nn.Linear(20, 40),
            nn.LeakyReLU(0.13),
            nn.Linear(40, 20),
            nn.LeakyReLU(0.13),
            nn.Linear(20, 1),
        ).cuda()
        opt = t.optim.AdamW(network.parameters(), lr=0.004, weight_decay=0.007)
        lr = t.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs, eta_min=0.00035)
        best = -1.0
        track = []
        for epoch in range(1, epochs + 1):
            network.train()
            total_loss = t.zeros((), device="cuda")
            for ids in t.randperm(len(y), device="cuda").split(batch):
                out = network(inputs[ids]).ravel()
                loss = nn.functional.binary_cross_entropy_with_logits(
                    out, label[ids], weight=weight[ids]
                )
                opt.zero_grad(set_to_none=True)
                loss.backward()
                opt.step()
                total_loss += loss.detach() * len(ids)
            lr.step()
            if epoch == 1 or epoch % 2 == 0 or epoch == epochs:
                network.eval()
                with t.no_grad():
                    prediction = network(dev).ravel().cpu().numpy()
                stats = grade(prediction, v, groups)
                track.append(dict(epoch=epoch, loss=float(total_loss.item() / len(y)), **stats))
                value = merit(stats)
                if value > best:
                    best = value
                    best_epoch = epoch
                    state = snapshot(network)
                    preferred = prediction
        saved.append(state)
        predictions.append(preferred)
        reports.append(dict(seed=seed, best=best_epoch, history=track))
        print("selected", seed, best_epoch, grade(preferred, v, groups), flush=True)
    params = {k: np.stack([s[k] for s in saved]) for k in saved[0]}
    params.update(center=center, scale=scale)
    cuda = np.mean(predictions, axis=0)
    result = evaluate(mode, u, params)
    error = float(np.max(np.abs(cuda - result)))
    np.testing.assert_allclose(result, cuda, atol=0.0005, rtol=0.0001)
    grades = {
        key: grade(z, v, groups)
        for key, z in [("hydraulic", u[:, 0]), ("graph", u[:, 6]), ("fusion", result)]
    }
    dest = STUDY / "trained"
    model = dest / (mode + "-priority.npz")
    np.savez(model, **params)
    metadata = dict(
        mode=mode,
        device=card,
        inputs=manifest,
        epochs=epochs,
        batch=batch,
        trainingCandidates=len(y),
        trainingTargets=total,
        trainingExposed=int(y.sum()),
        validationCandidates=len(v),
        validationTargets=targets,
        validationExposed=int(v.sum()),
        parameters=sum(a.size for a in saved[0].values()) * len(saved),
        history=reports,
        validation=grades,
        parity=error,
        seconds=round(time.perf_counter() - tick, 3),
        code={
            k: digest((ROOT / k).read_bytes()) for k in ("tools/fit_priority.py", "app/fused_rank.py")
        },
        weights=digest(model.read_bytes()),
    )
    (dest / (mode + "-priority.json")).write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf8"
    )
    print("validation", grades, "parity", error)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=MODES)
    parser.add_argument("--epochs", type=int, default=36)
    args = parser.parse_args()
    train(args.mode, args.epochs)
