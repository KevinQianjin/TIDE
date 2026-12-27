"""Fit a masked graph/temporal ranker from synthetic training episodes.

Only this development process depends on PyTorch. Candidate generation
receives observations only. Truth enters supervised targets and evaluation
after each feature matrix is fixed. Never pass a blind-test seed or label.
"""

from pathlib import Path
import sys
import argparse
import json
import time
import os


ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "tools")]
# Use the runtime OpenBLAS build to avoid mixing two OpenMP runtimes.
if (ROOT / "runtime/lib/numpy").is_dir() and sys.version_info[:2] == (3, 14):
    sys.path.insert(0, str(ROOT / "runtime/lib"))
import numpy as np  # noqa: E402

from six_examples import BASE, SPLITS, sources  # noqa: E402
from six_rank import PHYSICS, GRAPH, RANKERS, layers, NORM, forward  # noqa: E402
from receipts import digest, require  # noqa: E402

SEED = 20116057
STUDY = ROOT / "reports/autonomy"


def read(mode, split):
    folder = BASE / mode
    meta = json.loads((folder / f"{split}.json").read_bytes())
    require(
        meta["mode"] == mode
        and meta["split"] == split
        and (meta["seed"], meta["scenes"]) == SPLITS[split]
    )
    require(meta["sources"] == sources(mode))
    data = [[] for _ in range(4)]
    for file, proof in sorted(meta["weights"].items()):
        src = folder / file
        require(src.parent == folder and digest(src.read_bytes()) == proof)
        with np.load(src, allow_pickle=False) as z:
            for k, name in enumerate(("features", "nodes", "labels", "stats")):
                data[k].append(z[name])
    x, nodes, labels, scenes = map(np.concatenate, data)
    require(len(x) == len(nodes) == len(labels) == sum(scenes[:, 1]) == meta["candidates"])
    require(sorted(scenes[:, 0]) == list(range(meta["scenes"])))
    return dict(x=x, nodes=nodes, y=labels, scenes=scenes, meta=meta)


def evaluation(scores, data):
    # Fixed dispatch budgets, one score per scene, all faults in denominator.
    hits = np.zeros((scores.shape[1], 6), int)
    budgets = [1, 2, 4, 8, 12, 24]
    cursor = 0
    reciprocal = np.zeros(scores.shape[1])
    y = data["y"]
    for j, count, _, _, *rest in data["scenes"]:
        sl = slice(cursor, cursor + count)
        order = np.argsort(-scores[sl].round(6), axis=0, kind="stable")
        correct = y[sl][order]
        for t, b in enumerate(budgets):
            hits[:, t] += np.sum(correct[:b], axis=0)
        reciprocal += np.sum(correct / (1.0 + np.arange(count)[:, None]), axis=0)
        cursor += count
    return {
        name: dict(
            front=list(map(int, hits[k])),
            rankValue=round(float(reciprocal[k]), 5),
            utility=round(float(hits[k] @ np.array([0.05, 0.10, 0.25, 0.30, 0.2, 0.1])), 4),
        )
        for k, name in enumerate(RANKERS[: len(hits)])
    }


def model_class(torch):
    nn = torch.nn

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.bank = nn.ModuleDict({k: nn.Linear(a, b) for k, (a, b) in layers().items()})
            self.drop = nn.Dropout(0.075)

        def forward(self, f, nodes):
            h = self.bank
            p = torch.tanh(h["physical"](f[:, PHYSICS]))
            g = torch.tanh(h["graph"](f[:, GRAPH]))
            c = torch.tanh(h["context"](f))
            ok = nodes[..., 11] > 0.5
            v = torch.tanh(h["embed"](nodes))
            energy = h["query"](v) @ h["key"](v).transpose(-1, -2) * float(NORM)
            w = torch.softmax(energy.masked_fill(~ok[:, :, None, :], -10000.0), dim=-1)
            m = torch.tanh(v + w @ h["value"](v))
            edge = (m * ok[..., None]).sum(2) / ok.sum(2, keepdim=True).clamp_min(1)
            valid = ok.any(2)
            votes = (h["edge"](edge) * h["root"](c)[:, None, :]).sum(-1) * float(NORM)
            weight = torch.softmax(votes.masked_fill(~valid, -10000.0), dim=-1)
            near = (edge * weight[:, :, None]).sum(1)
            avg = edge.sum(1) / valid.sum(1, keepdim=True).clamp_min(1)
            t = torch.tanh(h["time"](torch.cat([c, near, avg], dim=-1)))
            expert = torch.cat(
                [h["p"](self.drop(p)), h["g"](self.drop(g)), h["t"](self.drop(t))], dim=-1
            )
            gate = torch.softmax(h["gate"](c), dim=-1)
            hidden = torch.tanh(h["blend"](torch.cat([p, g, t], dim=-1)))
            combined = (gate * expert).sum(1, keepdim=True) + h["adjust"](self.drop(hidden))
            return torch.cat([expert, combined], dim=-1), gate

    return Net


def export(net, mean, inv):
    w = dict(mean=mean, inv=inv)
    for k, layer in net.bank.items():
        w[k + "W"] = layer.weight.detach().cpu().numpy().T.copy()
        w[k + "B"] = layer.bias.detach().cpu().numpy().copy()
    return w


def evaluate_numpy(data, w):
    pairs = [
        forward(data["x"][i : i + 2048], data["nodes"][i : i + 2048], w)
        for i in range(0, len(data["y"]), 2048)
    ]
    return tuple(map(np.concatenate, zip(*pairs, strict=True)))


def fit_platt(x, labels):
    # Unweighted held-out calibration with a monotone logit and a small ridge.
    x = x.astype(float)
    y = labels.astype(float)
    mean, std = x.mean(), max(0.001, x.std())
    design = np.column_stack([(x - mean) / std, np.ones(len(x))])
    beta = np.array([0.5, np.log((y.sum() + 1.0) / (len(y) - y.sum() + 1.0))])
    ridge = np.array([0.04, 0.002])
    for _ in range(50):
        z = np.clip(design @ beta, -32, 32)
        p = 1.0 / (1.0 + np.exp(-z))
        grad = design.T @ (p - y) + ridge * beta
        curv = (design.T * (p * (1.0 - p))) @ design + np.diag(ridge)
        update = np.linalg.solve(curv, grad)
        beta -= update / max(1.0, abs(update).max() / 1.5)
        if np.linalg.norm(update) < 1e-7:
            break
    return [max(1.0e-6, float(beta[0] / std)), float(beta[1] - beta[0] * mean / std)]


def utility_cut(p, data):
    # A dispatch is useful only with enough expected benefit. Evaluate a
    # budgeted frontier on calibration episodes, never on the final study.
    # Price a missed hidden incident at 100 field calls for dispatch
    # planning, subject to an independent calibration envelope. These are
    # acquisition utilities only. Every test is still fully charged.
    options = []
    for cut in [
        0.005,
        0.008,
        0.012,
        0.016,
        0.02,
        0.025,
        0.035,
        0.05,
        0.075,
        0.10,
        0.15,
        0.20,
        0.25,
        0.30,
        0.4,
        0.5,
        0.6,
        0.7,
    ]:
        at = hits = calls = 0
        for _, count, *_tail in data["scenes"]:
            local = p[at : at + count]
            order = np.argsort(-local, kind="stable")[:12]
            chosen = order[local[order] >= cut]
            hits += int(data["y"][at + chosen].sum())
            calls += len(chosen)
            at += count
        options.append(
            dict(
                cut=cut,
                hits=hits,
                calls=calls,
                perScene=round(calls / len(data["scenes"]), 5),
                value=round(hits - 0.010 * calls, 4),
            )
        )
    viable = [r for r in options if r["perScene"] <= 7.0] or options
    return max(viable, key=lambda r: (r["value"], r["hits"], -r["calls"]))["cut"], options


def rivals(data, rng):
    rivals = np.arange(len(data["y"]), dtype="i8")
    cursor = 0
    for _, count, *_ in data["scenes"]:
        ids = np.arange(cursor, cursor + count)
        pos = ids[data["y"][ids]]
        neg = ids[~data["y"][ids]]
        if len(pos) and len(neg):
            # Hard within-episode competitors and independent alternatives.
            branch = int(rng.choice([0, 6, 27, 27]))
            if rng.random() < 0.8:
                neg = neg[np.argsort(-data["x"][neg, branch], kind="stable")[:10]]
            rivals[pos] = rng.choice(neg, len(pos), replace=True)
        cursor += count
    return rivals


def train(torch, mode, epochs, run, seed, device, pilot):
    rng = np.random.default_rng(seed)
    torch.manual_seed(seed)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    started = time.monotonic()
    training = read(mode, "pilot" if pilot else "train")
    valid = read(mode, "pilot" if pilot else "validation")
    mean = training["x"].mean(axis=0, dtype="f8").astype("f4")
    inv = (1.0 / np.maximum(training["x"].std(axis=0, dtype="f8"), 0.05)).astype("f4")

    def tensor(d):
        f = np.clip((d["x"] - mean) * inv, -8.0, 8.0)
        return [torch.as_tensor(q, device=device) for q in (f, d["nodes"], d["y"].astype("f4"))]

    shapes = [len(training["y"]), int(training["y"].sum()), len(valid["y"]), int(valid["y"].sum())]
    x, nodes, y = tensor(training)
    vx, vn, vy = tensor(valid)
    net = model_class(torch)().to(device)
    opt = torch.optim.AdamW(net.parameters(), lr=0.0035, weight_decay=0.002, foreach=False)
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs, eta_min=0.00015)
    pos_weight = torch.tensor(
        min(16.0, np.sqrt((len(y) - shapes[1]) / shapes[1])), device=device, dtype=torch.float32
    )
    weights = torch.tensor([0.18, 0.12, 0.28, 1.0], device=device)
    print(mode, device, run, "training/positive/validation/positive", shapes, flush=True)
    bestkey = None
    history = []
    batch = 1536
    for epoch in range(epochs):
        net.train()
        index = torch.randperm(len(y), device=device)
        rivals_at = torch.as_tensor(rivals(training, rng), device=device)
        accum = torch.zeros((), device=device)
        for ids in index.split(batch):
            opt.zero_grad(set_to_none=True)
            # Auxiliary experts, plus an explicit preference for a fault over
            # other ambiguous candidates in the very same commissioning test.
            alt = rivals_at[ids]
            n = len(ids)
            joint = torch.cat([ids, alt])
            predicted, _ = net(x[joint], nodes[joint])
            target = y[ids, None].expand(-1, 4)
            loss = torch.nn.functional.binary_cross_entropy_with_logits(
                predicted[:n], target, pos_weight=pos_weight, reduction="none"
            )
            pair = torch.nn.functional.softplus(predicted[n:] - predicted[:n]) * (alt != ids)[:, None]
            cost = ((loss + 0.60 * pos_weight * pair) * weights).sum(1).mean()
            cost.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 5.0)
            opt.step()
            accum += cost.detach() * n
        schedule.step()
        net.eval()
        with torch.no_grad():
            vals = [net(vx[k : k + 4096], vn[k : k + 4096]) for k in range(0, len(vy), 4096)]
            z = torch.cat([v[0] for v in vals])
            loss = (
                torch.nn.functional.binary_cross_entropy_with_logits(
                    z, vy[:, None].expand(-1, 4), pos_weight=pos_weight, reduction="none"
                )
                .mean(0)
                .cpu()
                .numpy()
            )
            test = z.cpu().numpy()
            outcome = evaluation(test, valid)
            criterion = outcome["mixture"]["utility"]
            key = (criterion, -round(float(loss[-1]), 6))
            history.append(
                dict(
                    epoch=epoch + 1,
                    objective=round(float(accum.item() / len(y)), 7),
                    validation=[round(float(s), 7) for s in loss],
                    score=outcome,
                )
            )
            if bestkey is None or key > bestkey:
                bestkey = key
                best = export(net, mean, inv)
                best_stage = epoch + 1
                expected = test.copy()
                expected_gate = torch.cat([v[1] for v in vals]).cpu().numpy()
        if not (epoch % 3) or epoch == epochs - 1:
            print(
                epoch + 1,
                round(time.monotonic() - started, 1),
                history[-1]["objective"],
                outcome["mixture"]["front"],
                best_stage,
                flush=True,
            )
    scores, gates = evaluate_numpy(valid, best)
    delta = float(np.max(abs(scores[:, :4] - expected)))
    max_gate = float(np.max(abs(gates - expected_gate)))
    require(delta < 0.001 and max_gate < 0.0001, "Export differs from training")
    summary = evaluation(scores, valid)
    chosen = max(RANKERS, key=lambda k: (summary[k]["utility"], summary[k]["rankValue"]))
    print("Validation", chosen, summary, "max errors", delta, max_gate, flush=True)
    calibration = read(mode, "pilot" if pilot else "calibration")
    scores, gates = evaluate_numpy(calibration, best)
    y = calibration["y"]
    lines = np.array([fit_platt(z, y) for z in scores.T])
    index = RANKERS.index(chosen)
    a, b = lines[index]
    prob = 1.0 / (1.0 + np.exp(-np.clip(scores[:, index].astype(float) * a + b, -30.0, 30.0)))
    cut, frontier = utility_cut(prob, calibration)
    best.update(calibration=lines, choice=np.int32(index), cut=float(cut))
    target = BASE / mode
    weights_file = target / (run + ".npz")
    np.savez_compressed(weights_file, **best)
    report = dict(
        device=torch.cuda.get_device_name(0) if device == "cuda" else "CPU",
        torch=str(torch.__version__),
        cuda=torch.version.cuda if device == "cuda" else None,
        mode=mode,
        seed=seed,
        epochs=epochs,
        best=best_stage,
        selection=chosen,
        controls=list(RANKERS),
        budgets=[1, 2, 4, 8, 12, 24],
        validation=summary,
        history=history,
        portability=dict(maxLogit=delta, maxGates=max_gate),
        cut=cut,
        planning=dict(callPenalty=0.01, calibrationLimit=7.0, targetLimit=12),
        calibration=lines.tolist(),
        frontier=frontier,
        generation=[d["meta"] for d in (training, valid, calibration)],
        seconds=round(time.monotonic() - started, 3),
        gates=gates.mean(0).tolist(),
        nominalBrier=float(np.mean((prob - y) ** 2)),
        parameters=int(sum(q.numel() for q in net.parameters())),
        sha256=digest(weights_file.read_bytes()),
        software={
            f: digest((ROOT / f).read_bytes()) for f in ("tools/train_six.py", "app/six_rank.py")
        },
    )
    (target / (run + ".json")).write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print(
        "Calibrated",
        chosen,
        cut,
        [r for r in frontier if r["cut"] == cut],
        report["seconds"],
        flush=True,
    )
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("supply", "drain"), required=True)
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--trial", default="attention")
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--cpu", action="store_true")
    parser.add_argument("--torch-dir", type=Path)
    parser.add_argument("--install", action="store_true")
    p = parser.parse_args()
    require(p.trial.isalnum() and p.epochs >= 1 and not (p.pilot and p.install))
    if p.torch_dir:
        sys.path.insert(0, str(p.torch_dir.resolve(strict=True)))
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
    import torch

    dev = "cpu" if p.cpu else "cuda"
    run = "smoke" if p.pilot else p.trial
    report = train(torch, p.mode, p.epochs, run, p.seed, dev, p.pilot)
    if p.install:
        weights = (BASE / p.mode / (run + ".npz")).read_bytes()
        require(digest(weights) == report["sha256"])
        (ROOT / "data/autonomy" / (p.mode + "-attention.npz")).write_bytes(weights)
        (STUDY / (p.mode + "-training.json")).write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf8"
        )


if __name__ == "__main__":
    main()
