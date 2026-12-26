"""CUDA graph training and an inference parity check. No use of holdout scenes.
Reference evaluation uses only the exported NumPy weights and the CPU path.
"""

import json
import argparse
import time
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from training_runtime import acceleration, ROOT
import numpy as np
from sparse_library import SPLITS, read
from hydraulic_rank import EDGES, LAYERS, decode, features, rank
from telemetry import install, observe
from adaptive_meter import graph

HIDDEN = 24
SEED = 9103945


def input_row(mode, r, coverage, offline, seed, rotate=False):
    ids, _ = install(mode, int(coverage), int(offline), seed, rotate)
    env = np.full(r["signal"].shape[1] if mode == "drain" else 1, r["band"])
    y = observe(mode, r["signal"], env, ids, seed + 1)
    return decode(y, mode)


def save_weights(net):
    result = {}
    for j, p in enumerate(net.layers):
        result[f"w{j}"] = np.ascontiguousarray(p.weight.detach().cpu().numpy().T)
        result[f"b{j}"] = p.bias.detach().cpu().numpy().copy()
    result["out"] = net.out.weight.detach().cpu().numpy().T.copy()
    result["bias"] = net.out.bias.detach().cpu().numpy().copy()
    return result


def fit(mode, epochs, reference):
    t, card = acceleration()
    seed = SEED + int(mode == "drain")
    t.manual_seed(seed)
    np.random.seed(seed)
    rand = np.random.default_rng(seed)
    device = "cuda"
    t.use_deterministic_algorithms(True)
    nn = t.nn
    g = graph(mode)
    n = len(g["head"])

    def tensor(a, dtype=t.float32):
        return t.as_tensor(np.asarray(a).copy(), device=device, dtype=dtype)

    # Each directional operator averages neighbours. During fitting, edge
    # dropout represents small errors in the recorded pipe connectivity.
    adjacency = []
    for key in EDGES:
        counts = np.diff(g[key + "Ptr"])
        targets = np.repeat(np.arange(n), counts)
        send = g[key + "Idx"]
        adjacency.append(
            (tensor(send, t.long), tensor(targets, t.long), tensor(1.0 / counts.clip(1)[:, None]))
        )

    class Sage(nn.Module):
        def __init__(self, width):
            super().__init__()
            self.layers = nn.ModuleList(
                [nn.Linear(width, HIDDEN)] + [nn.Linear(4 * HIDDEN, HIDDEN) for _ in range(LAYERS)]
            )
            self.out = nn.Linear(HIDDEN, 1)

        def forward(self, h):
            edges = adjacency
            if self.training:
                edges = []
                for send, targets, weights in adjacency:
                    retain = t.rand(len(send), device=device) > 0.025
                    edges.append((send[retain], targets[retain], weights))
            for j, layer in enumerate(self.layers):
                if j:
                    cols = [h]
                    for send, targets, weights in edges:
                        v = t.zeros_like(h)
                        v.index_add_(0, targets, h.index_select(0, send))
                        cols.append(v * weights)
                    h = t.cat(cols, 1)
                h = nn.functional.leaky_relu(layer(h), negative_slope=0.1)
            return self.out(h).ravel()

    # Fixed validation data, separate random streams and layouts.
    start = time.monotonic()
    validation = []
    for j in range(SPLITS["validation"][1]):
        r = read(mode, "validation", j)
        if not json.loads(str(r["grade"]))["ok"]:
            raise ArithmeticError("Unqualified validation sensor trace")
        obs = input_row(
            mode, r, (50, 20, 10, 5)[(j + j // 4) % 4], (0, 10, 20, 30)[j // 4], seed + 30100 + 10 * j
        )
        validation.append((features(mode, obs), r["ids"]))
    width = validation[0][0].shape[1]
    model = Sage(width).to(device)
    optimizer = t.optim.AdamW(model.parameters(), lr=0.003, weight_decay=0.001)
    scheduler = t.optim.lr_scheduler.CosineAnnealingLR(optimizer, epochs, eta_min=0.00025)
    train_count = SPLITS["fit"][1]
    print("training", mode, n, card, "width", width, flush=True)
    # Cache unaugmented solver outputs on the host, never validation labels in the optimiser.
    training = [read(mode, "fit", j) for j in range(train_count)]
    failed = [j for j, r in enumerate(training) if not json.loads(str(r["grade"]))["ok"]]
    if failed:
        raise ArithmeticError(f"Solver traces did not pass {failed}")
    best = -1.0
    log = []
    for epoch in range(epochs):
        begin = time.monotonic()
        loss_tot = 0.0
        model.train()
        for step, j in enumerate(rand.permutation(train_count)):
            r = training[j]
            coverage = int(rand.choice([5, 10, 20, 50]))
            offline = int(rand.choice([0, 10, 20, 30]))
            obs = input_row(
                mode,
                r,
                coverage,
                offline,
                int(rand.integers(1_000_000, 9_000_000)),
                rotate=bool(step % 2),
            )
            train = tensor(features(mode, obs))
            target = tensor(r["ids"], t.long)
            weight = tensor(0.5 + 0.01 * r["truth"])
            optimizer.zero_grad(set_to_none=True)
            z = model(train)
            yes = z[target]
            neg = z.index_fill(0, target, -100.0)
            # Balanced, hard-negative ranking. Outputs are *scores*, not
            # posterior odds, and will never be multiplied by likelihoods.
            positive = (nn.functional.softplus(-yes) * weight).mean()
            background = nn.functional.softplus(neg).mean()
            hard = nn.functional.softplus(neg.topk(max(256, 4 * len(target))).values).mean()
            loss = positive + 0.68 * background + 0.32 * hard
            loss.backward()
            t.nn.utils.clip_grad_norm_(model.parameters(), 4.0)
            optimizer.step()
            loss_tot += float(loss.detach().item())
        scheduler.step()
        model.eval()
        pos = []
        with t.no_grad():
            for x, y in validation:
                score = model(tensor(x)).cpu().numpy()
                z = np.argsort(-score, kind="stable")
                ranks = np.empty(len(z), int)
                ranks[z] = np.arange(1, len(z) + 1)
                pos.extend(ranks[y])
        p = np.array(pos)
        measure = float(np.mean(1.0 / np.log2(1 + p) + 0.35 * (p <= 24) + 0.15 * (p <= 96)))
        rec = dict(
            epoch=epoch + 1,
            objective=measure,
            loss=loss_tot / train_count,
            recall24=float(np.mean(p <= 24)),
            recall96=float(np.mean(p <= 96)),
            medianRank=float(np.median(p)),
            seconds=time.monotonic() - begin,
        )
        log.append(rec)
        print(
            "epoch",
            epoch + 1,
            round(rec["loss"], 4),
            round(measure, 5),
            round(rec["recall24"], 4),
            round(rec["seconds"], 2),
            flush=True,
        )
        if measure > best:
            best = measure
            best_epoch = epoch + 1
            state = save_weights(model)
            np.savez(ROOT / ".run" / ("checkpoint-" + mode + ".npz"), **state)
    # A held-out inference call must agree between the GPU network and
    # portable NumPy path. It never supplies targets or grades to the policy.
    with t.no_grad():
        for j, p in enumerate(model.layers):
            p.weight.copy_(tensor(state[f"w{j}"].T))
            p.bias.copy_(tensor(state[f"b{j}"]))
        model.out.weight.copy_(tensor(state["out"].T))
        model.out.bias.copy_(tensor(state["bias"]))
        r = read(mode, "validation", 0)
        obs = input_row(mode, r, 10, 20, seed + 30100)
        cuda_out = model(tensor(features(mode, obs))).cpu().numpy()
        portable = rank(mode, obs, state)
        difference = float(np.max(np.abs(cuda_out - portable)))
        np.testing.assert_allclose(cuda_out, portable, atol=0.0005, rtol=0.0001)
    out = ROOT / "data/adaptive" if reference else ROOT / ".run"
    dest = out / (mode + "-gnn.npz")
    np.savez(dest, **state)
    info = dict(
        mode=mode,
        epochs=epochs,
        nodes=n,
        steps=train_count * epochs,
        bestEpoch=best_epoch,
        fitScenes=train_count,
        validationScenes=len(validation),
        hardware=card,
        adjacency=EDGES,
        width=width,
        hidden=HIDDEN,
        layers=LAYERS,
        seed=seed,
        dropout=0.025,
        inferenceParityMax=difference,
        bytes=dest.stat().st_size,
        parameters=sum(x.size for x in state.values()),
        gpuMB=t.cuda.max_memory_allocated() // 1048576,
        sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),
        elapsed=time.monotonic() - start,
        trajectory=log,
    )
    out = ROOT / "reports/adaptive" if reference else ROOT / ".run"
    (out / (mode + "-training.json")).write_text(json.dumps(info, indent=2) + "\n", encoding="utf8")
    print("done", mode, best_epoch, difference, info["elapsed"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["supply", "drain"], required=True)
    p.add_argument("--epochs", type=int, default=18)
    p.add_argument("--reference", action="store_true")
    opt = p.parse_args()
    fit(opt.mode, opt.epochs, opt.reference)
