"""Fine-tune the directional GraphSAGE ranker for silent links on CUDA."""

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from training_runtime import ROOT, acceleration
import numpy as np
from adaptive_meter import graph
from field_graph import near_signal, predict, vector
from hydraulic_rank import EDGES, LAYERS, decode, parameters
from model_examples import MODES, SPLIT, STUDY, filename
from train_graph import save_weights

SEED = 768153309


def example(mode, split, j):
    with np.load(filename(mode, split, j), allow_pickle=False) as f:
        decoded = decode(f["samples"], mode)
        ids, lag, quality, y, met = decoded
        obs = (ids, lag, quality, (y / float(np.clip(f["sigma"], 1.0, 2.2))).astype("f4"), met)
        n = len(graph(mode)["head"])
        live = np.unpackbits(f["live"])[:n].astype(bool)
        x = vector(mode, obs, live)
        target = f["ids"]
        importance = np.clip(near_signal(mode, obs)[target] / 5.0, 0.12, 1.0) ** 2
        return x, live, target, importance


def train(mode, epochs, smoke):
    t, card = acceleration()
    t.use_deterministic_algorithms(True)
    t.backends.cuda.matmul.allow_tf32 = False
    seed = SEED + MODES.index(mode)
    t.manual_seed(seed)
    rng = np.random.default_rng(seed)
    nn = t.nn
    g = graph(mode)
    n = len(g["head"])
    hidden = 24
    first = example(mode, "train", 0)[0]
    width = first.shape[1]

    def tensor(a, dtype=t.float32, where="cuda"):
        return t.as_tensor(np.asarray(a).copy(), dtype=dtype, device=where)

    edges = []
    for key in EDGES:
        degree = np.diff(g[key + "Ptr"])
        target = np.repeat(np.arange(n), degree)
        edges.append(
            (
                tensor(g[key + "Idx"], t.long),
                tensor(target, t.long),
                tensor(1.0 / np.maximum(1, degree)[:, None]),
            )
        )

    class Network(nn.Module):
        def __init__(self):
            super().__init__()
            self.layers = nn.ModuleList(
                [nn.Linear(width, hidden)] + [nn.Linear(4 * hidden, hidden) for _ in range(LAYERS)]
            )
            self.out = nn.Linear(hidden, 1)

        def forward(self, x):
            for j, layer in enumerate(self.layers):
                if j:
                    blocks = [x]
                    for source, targets, inv in edges:
                        block = t.zeros_like(x)
                        block.index_add_(0, targets, x.index_select(0, source))
                        blocks.append(block * inv)
                    x = t.cat(blocks, 1)
                x = nn.functional.leaky_relu(layer(x), negative_slope=0.1)
            return self.out(x).flatten()

    model = Network().cuda()
    before = parameters(mode)

    def load_state(w):
        with t.no_grad():
            for k, layer in enumerate(model.layers):
                a = tensor(w[f"w{k}"].T)
                layer.weight.zero_()
                layer.weight[:, : a.shape[1]].copy_(a)
                layer.bias.copy_(tensor(w[f"b{k}"]))
            model.out.weight.copy_(tensor(w["out"].T))
            model.out.bias.copy_(tensor(w["bias"]))

    load_state(before)
    print("Training on", card, mode, n, width, "features", flush=True)
    tick = time.perf_counter()
    trainset = []
    validation = []
    # Use compressed feature storage. All message passing and optimisation
    # runs at full precision. Leave headroom for the desktop and WebGL.
    free = t.cuda.mem_get_info()[0]
    use = min(0.58 * free, free - 2450 * 1024**2)
    budget = max(0, int(use // (n * (2 * width + 2))))
    for part, dest in [("validation", validation), ("train", trainset)]:
        for j in range((4 if part == "validation" else 12) if smoke else SPLIT[part][1]):
            x, live, ids, imp = example(mode, part, j)
            where = "cuda" if len(trainset) + len(validation) < budget else "cpu"
            dest.append(
                (
                    tensor(x, t.float16, where),
                    tensor(live, t.bool, where),
                    tensor(ids, t.long),
                    tensor(imp),
                )
            )
            if (j + 1) % 64 == 0:
                print(part, j + 1, "ready", round(time.perf_counter() - tick, 1), flush=True)

    def evaluate():
        model.eval()
        position = []
        with t.no_grad():
            for x, live, ids, _ in validation:
                z = model(x.to(device="cuda", dtype=t.float32))
                z = z.masked_fill(live.cuda(), -1.0e9)
                # Stable evaluation on the portable host, including ties.
                result = z.cpu().numpy()
                order = np.argsort(-result, kind="stable")
                ranks = np.empty(len(order), int)
                ranks[order] = np.arange(1, len(order) + 1)
                position.extend(ranks[ids.cpu().numpy()])
        a = np.asarray(position)
        return dict(
            targets=len(a),
            meanDiscount=float(np.mean(1 / np.log2(a + 1))),
            recall24=float(np.mean(a <= 24)),
            recall96=float(np.mean(a <= 96)),
            medianRank=float(np.median(a)),
        )

    baseline = evaluate()
    print("Transfer start", baseline, flush=True)

    def merit(x):
        return x["meanDiscount"] + 0.75 * x["recall24"] + 0.35 * x["recall96"]

    best = merit(baseline)
    best_epoch = 0
    state = save_weights(model)
    opt = t.optim.AdamW(model.parameters(), lr=0.0016, weight_decay=0.001)
    lr = t.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs, eta_min=0.00010)
    records = []
    for it in range(epochs):
        model.train()
        loss_sum = t.zeros((), device="cuda")
        for j in rng.permutation(len(trainset)):
            x, live, ids, w = trainset[j]
            opt.zero_grad(set_to_none=True)
            scores = model(x.to(device="cuda", dtype=t.float32))
            pos = scores[ids]
            neg = scores.masked_fill(live.cuda(), -100.0).index_fill(0, ids, -100.0)
            # A smooth pair-ranking term penalises hard false proposals.
            # These logits only select visits. They are not probabilities.
            hn = t.topk(neg, 192).values
            soft = nn.functional.softplus
            positive = (soft(-pos) * w).mean()
            margin = (soft(0.6 + hn[None, :] - pos[:, None]) * w[:, None]).mean()
            loss = positive + 0.30 * margin + 0.35 * soft(neg).mean() + 0.18 * soft(hn).mean()
            loss.backward()
            t.nn.utils.clip_grad_norm_(model.parameters(), 3.0)
            opt.step()
            loss_sum += loss.detach()
        lr.step()
        grade = evaluate()
        grade.update(epoch=it + 1, loss=float(loss_sum.item() / len(trainset)))
        records.append(grade)
        if merit(grade) > best:
            best = merit(grade)
            best_epoch = it + 1
            state = save_weights(model)
            np.savez(STUDY / (mode + "-checkpoint.npz"), **state)
        print(
            "epoch",
            it + 1,
            "loss",
            round(grade["loss"], 5),
            "@24",
            round(grade["recall24"], 5),
            "@96",
            round(grade["recall96"], 5),
            "best",
            best_epoch,
            "elapsed",
            round(time.perf_counter() - tick, 1),
            flush=True,
        )
    load_state(state)
    model.eval()
    x = example(mode, "validation", 0)[0]
    with t.no_grad():
        cuda = model(tensor(x)).cpu().numpy()
    portable = predict(mode, x, state)
    delta = float(np.max(np.abs(cuda - portable)))
    np.testing.assert_allclose(portable, cuda, atol=0.0005, rtol=0.0001)
    dest = STUDY / ("smoke" if smoke else "trained")
    dest.mkdir(exist_ok=True)
    out = dest / (mode + "-selection.npz")
    np.savez(out, **state)

    def sha(file):
        return hashlib.sha256(file.read_bytes()).hexdigest()

    metadata = dict(
        mode=mode,
        card=card,
        seed=seed,
        n=n,
        width=width,
        hidden=hidden,
        layers=LAYERS,
        parameters=sum(v.size for v in state.values()),
        epochs=epochs,
        train=len(trainset),
        validation=len(validation),
        trainingLabels=sum(len(r[2]) for r in trainset),
        baseline=baseline,
        best=best_epoch,
        history=records,
        parity=delta,
        seconds=round(time.perf_counter() - tick, 3),
        weights=sha(out),
        baseWeights=sha(ROOT / ("data/adaptive/" + mode + "-gnn.npz")),
        inputs=json.loads((STUDY / "generated.json").read_bytes()),
        code={
            f: sha(ROOT / f)
            for f in ["tools/fit_selection.py", "app/field_graph.py", "app/hydraulic_rank.py"]
        },
    )
    (dest / (mode + "-training.json")).write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf8"
    )
    print("selected", mode, best_epoch, "parity", delta, "weights", metadata["weights"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=MODES)
    p.add_argument("--epochs", type=int, default=22)
    p.add_argument("--smoke", action="store_true")
    a = p.parse_args()
    train(a.mode, a.epochs, a.smoke)
