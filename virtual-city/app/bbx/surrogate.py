"""Learned forward-model surrogate: pure-numpy MLP over (world, probe) features. R-17."""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np

from .contracts import Probe, ProbeSpace, SensorConfig, WorldSpec

WORLD_DIM = 39  # 36 one-hot (kind x slot) + 3 normalised feature params
PROBE_DIM = 6   # entry one-hot(3) + sin/cos angle + speed/4
FEATURE_DIM = WORLD_DIM + PROBE_DIM
DEFAULT_WEIGHTS = Path(__file__).with_name("surrogate_weights.npz")
_KIND = {"peg": 0, "wall": 1, "friction": 2}
_PARAM_SCALE = np.array([0.45, 0.9, 0.35], dtype=np.float64)


def encode_worlds(worlds: list[WorldSpec] | tuple[WorldSpec, ...]) -> np.ndarray:
    """World feature matrix: kind/slot one-hole + normalised kind parameters."""
    out = np.zeros((len(worlds), WORLD_DIM), dtype=np.float64)
    for i, world in enumerate(worlds):
        for feature in world.features:
            kind = _KIND[feature.kind]
            if not 0 <= feature.slot < 12:
                raise ValueError(f"slot {feature.slot} outside 0..11")
            out[i, kind * 12 + feature.slot] = 1.0
            out[i, 36 + kind] = feature.param / _PARAM_SCALE[kind]
    return out


def encode_probes(probes: list[Probe] | tuple[Probe, ...]) -> np.ndarray:
    out = np.zeros((len(probes), PROBE_DIM), dtype=np.float64)
    for i, probe in enumerate(probes):
        if not 0 <= probe.entry < 3:
            raise ValueError(f"entry {probe.entry} outside 0..2")
        out[i, probe.entry] = 1.0
        rad = math.radians(probe.angle)
        out[i, 3] = math.sin(rad)
        out[i, 4] = math.cos(rad)
        out[i, 5] = probe.speed / 4.0
    return out


def _pair_features(worlds, probes, world_features=None, probe_features=None):
    wf = encode_worlds(worlds) if world_features is None else world_features
    pf = encode_probes(probes) if probe_features is None else probe_features
    n_worlds, n_probes = len(worlds), len(probes)
    return np.concatenate(
        (np.repeat(wf, n_probes, axis=0), np.tile(pf, (n_worlds, 1))), axis=1
    )


def _forward(params, x):
    w1, b1, w2, b2, w3, b3 = params
    a1 = np.maximum(0.0, x @ w1 + b1)
    a2 = np.maximum(0.0, a1 @ w2 + b2)
    return a2 @ w3 + b3, (a1, a2)


class SurrogatePredictor:
    """Callable predictor backed by a trained numpy MLP (W, P, 3) grid."""

    def __init__(self, params, x_mean, x_std, y_mean, y_std, metadata=None) -> None:
        self.params = tuple(np.asarray(p, dtype=np.float64) for p in params)
        self.x_mean = np.asarray(x_mean, dtype=np.float64)
        self.x_std = np.asarray(x_std, dtype=np.float64)
        self.y_mean = np.asarray(y_mean, dtype=np.float64)
        self.y_std = np.asarray(y_std, dtype=np.float64)
        self.metadata = dict(metadata or {})

    @property
    def hidden(self):
        return tuple(self.params[i].shape[1] for i in (0, 2))

    def __call__(self, worlds, probes) -> np.ndarray:
        worlds = list(worlds)
        probes = list(probes)
        if not worlds or not probes:
            return np.empty((len(worlds), len(probes), 3), dtype=np.float64)
        x = _pair_features(worlds, probes)
        xn = (x - self.x_mean) / self.x_std
        raw, _ = _forward(self.params, xn)
        y = raw * self.y_std + self.y_mean
        return y.reshape(len(worlds), len(probes), 3)

    predict_grid = __call__

    def save(self, path: str | Path = DEFAULT_WEIGHTS) -> None:
        names = ("w1", "b1", "w2", "b2", "w3", "b3")
        np.savez(
            path,
            **{name: value for name, value in zip(names, self.params, strict=True)},
            x_mean=self.x_mean, x_std=self.x_std,
            y_mean=self.y_mean, y_std=self.y_std,
            metadata=np.array(json.dumps(self.metadata)),
        )

    @classmethod
    def load(cls, path: str | Path = DEFAULT_WEIGHTS) -> "SurrogatePredictor":
        with np.load(path) as data:
            params = tuple(data[name] for name in ("w1", "b1", "w2", "b2", "w3", "b3"))
            return cls(
                params, data["x_mean"], data["x_std"], data["y_mean"], data["y_std"],
                json.loads(str(data["metadata"])),
            )


def train_surrogate(
    n_samples: int = 50_000,
    *,
    seed: int = 0,
    hidden: tuple[int, int] = (128, 64),
    epochs: int = 45,
    batch_size: int = 1024,
    lr: float = 1.5e-3,
    holdout_worlds: int = 100,
    out: str | Path | None = None,
) -> tuple[SurrogatePredictor, dict]:
    """Train the MLP on `n_samples` seeded (world, probe) simulator pairs.

    `n_samples` must be at least 50,000 for the R-17 claim. A held-out set of
    whole worlds is excluded from training and used for the accuracy/speed
    verdict (required accuracy: RMSE <= 2 * sensor sigma on every channel).
    """
    if n_samples < 50_000:
        raise ValueError("R-17 requires at least 50,000 simulator samples")
    from .family import enumerate_family
    from .sim import BoardSimulator

    family = enumerate_family()
    probes = ProbeSpace().probes()
    sim = BoardSimulator()
    rng = np.random.default_rng(seed)
    order = rng.permutation(len(family))
    n_hold = min(max(1, holdout_worlds), max(1, len(family) // 4))
    holdout_worlds_list = [family[int(i)] for i in order[:n_hold]]
    train_worlds = [family[int(i)] for i in order[n_hold:]]

    train_grid = sim.simulate_grid(train_worlds, probes)
    world_features = encode_worlds(train_worlds)
    probe_features = encode_probes(probes)
    wi = rng.integers(0, len(train_worlds), size=n_samples)
    pi = rng.integers(0, len(probes), size=n_samples)
    x = np.concatenate((world_features[wi], probe_features[pi]), axis=1)
    y = train_grid[wi, pi, :].astype(np.float64)

    x_mean = x.mean(axis=0)
    x_std = np.where(x.std(axis=0) > 1e-8, x.std(axis=0), 1.0)
    y_mean = y.mean(axis=0)
    y_std = np.where(y.std(axis=0) > 1e-8, y.std(axis=0), 1.0)
    xn = (x - x_mean) / x_std
    yn = (y - y_mean) / y_std

    dims = (FEATURE_DIM, hidden[0], hidden[1], 3)
    params = [
        rng.normal(0.0, math.sqrt(2.0 / dims[i]), size=(dims[i], dims[i + 1]))
        for i in range(3)
    ]
    biases = [np.zeros(dims[i + 1]) for i in range(3)]
    flat = params + biases  # order: w1,w2,w3,b1,b2,b3 -> reorder below
    order_idx = (0, 3, 1, 4, 2, 5)
    flat = [flat[i] for i in order_idx]
    m = [np.zeros_like(p) for p in flat]
    v = [np.zeros_like(p) for p in flat]
    beta1, beta2, eps = 0.9, 0.999, 1e-8
    step = 0
    for _ in range(epochs):
        perm = rng.permutation(n_samples)
        for start in range(0, n_samples, batch_size):
            idx = perm[start:start + batch_size]
            xb, yb = xn[idx], yn[idx]
            if len(xb) == 0:
                continue
            (w1, b1, w2, b2, w3, b3) = flat
            a1 = np.maximum(0.0, xb @ w1 + b1)
            a2 = np.maximum(0.0, a1 @ w2 + b2)
            pred = a2 @ w3 + b3
            dy = 2.0 * (pred - yb) / len(xb)
            grads = [None] * 6
            grads[4] = a2.T @ dy
            grads[5] = dy.sum(axis=0)
            da2 = dy @ w3.T
            da2[a2 <= 0.0] = 0.0
            grads[2] = a1.T @ da2
            grads[3] = da2.sum(axis=0)
            da1 = da2 @ w2.T
            da1[a1 <= 0.0] = 0.0
            grads[0] = xb.T @ da1
            grads[1] = da1.sum(axis=0)
            step += 1
            for i in range(6):
                m[i] = beta1 * m[i] + (1 - beta1) * grads[i]
                v[i] = beta2 * v[i] + (1 - beta2) * grads[i] ** 2
                mhat = m[i] / (1 - beta1 ** step)
                vhat = v[i] / (1 - beta2 ** step)
                flat[i] -= lr * mhat / (np.sqrt(vhat) + eps)

    predictor = SurrogatePredictor(
        tuple(flat), x_mean, x_std, y_mean, y_std,
        {"n_samples": n_samples, "seed": seed, "hidden": list(hidden), "epochs": epochs},
    )
    report = benchmark_surrogate(predictor, holdout_worlds_list, probes, sim)
    predictor.metadata.update(report)
    if out is not None:
        predictor.save(out)
    return predictor, report


def benchmark_surrogate(predictor, holdout_worlds, probes, simulator=None) -> dict:
    """Accuracy vs 2*sensor sigma and speedup vs analytic simulate_grid."""
    from .sim import BoardSimulator

    simulator = simulator or BoardSimulator()
    starts = time.perf_counter()
    truth = simulator.simulate_grid(holdout_worlds, probes)
    analytic_seconds = time.perf_counter() - starts
    starts = time.perf_counter()
    predicted = predictor(holdout_worlds, probes)
    surrogate_seconds = time.perf_counter() - starts
    rmse = np.sqrt(np.mean((predicted - truth) ** 2, axis=(0, 1)))
    threshold = 2.0 * SensorConfig().sigma()
    accuracy_ok = bool(np.all(rmse <= threshold))
    speedup = float(analytic_seconds / max(surrogate_seconds, 1e-12))
    return {
        "heldout_worlds": len(holdout_worlds),
        "prediction_rmse": [float(v) for v in rmse],
        "accuracy_threshold": [float(v) for v in threshold],
        "accuracy_ok": accuracy_ok,
        "analytic_seconds": float(analytic_seconds),
        "surrogate_seconds": float(surrogate_seconds),
        "speedup": speedup,
        "verdict": "winning" if accuracy_ok and speedup > 1.0 else "losing",
    }


def default_surrogate() -> SurrogatePredictor:
    """Load the committed weights; used by the evaluation row."""
    return SurrogatePredictor.load(DEFAULT_WEIGHTS)
