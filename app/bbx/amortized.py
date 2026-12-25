"""Amortised posterior q(world | fixed-probe observation history), pure numpy. R-18."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from .contracts import ProbeSpace, SensorConfig

DEFAULT_WEIGHTS = Path(__file__).with_name("amortized_weights.npz")
_OBS_SCALE = np.array([12.0, 4.0, 12.0], dtype=np.float64)


def _forward(params, x):
    w1, b1, w2, b2 = params
    a1 = np.maximum(0.0, x @ w1 + b1)
    return a1 @ w2 + b2, a1


def _slot_one_hots(worlds):
    n = len(worlds)
    tables = {kind: np.zeros((n, 12), dtype=np.float64) for kind in ("peg", "wall", "friction")}
    for i, world in enumerate(worlds):
        for feature in world.features:
            tables[feature.kind][i, feature.slot] = 1.0
    return tables["peg"], tables["wall"], tables["friction"]


class AmortizedPosterior:
    """MLP mapping a fixed-probe noisy history to a 1320-world posterior."""

    def __init__(self, params, x_mean, x_std, peg_oh, wall_oh, friction_oh, metadata=None):
        self.params = tuple(np.asarray(p, dtype=np.float64) for p in params)
        self.x_mean = np.asarray(x_mean, dtype=np.float64)
        self.x_std = np.asarray(x_std, dtype=np.float64)
        self.peg_oh = np.asarray(peg_oh, dtype=np.float64)
        self.wall_oh = np.asarray(wall_oh, dtype=np.float64)
        self.friction_oh = np.asarray(friction_oh, dtype=np.float64)
        self.metadata = dict(metadata or {})

    def _history_input(self, observations):
        if len(observations) and hasattr(observations[0], "vector"):
            vector = np.concatenate([o.vector() for o in observations])
        else:
            vector = np.asarray(observations, dtype=np.float64).reshape(-1)
        expected = int(self.metadata.get("budget", 8)) * 3
        if vector.shape != (expected,):
            raise ValueError(f"history length {vector.shape} != ({expected},)")
        return vector

    def posterior(self, observations) -> np.ndarray:
        x = self._history_input(observations)
        x = x / np.tile(_OBS_SCALE, x.size // 3)  # same scale the training statistics were computed on (A01)
        xn = (x - self.x_mean) / self.x_std
        logits, _ = _forward(self.params, xn[None, :])
        logits = logits[0]
        lp, lw, lf = logits[:12], logits[12:24], logits[24:36]
        world_logits = (
            lp @ self.peg_oh.T + lw @ self.wall_oh.T + lf @ self.friction_oh.T
        )
        world_logits -= np.max(world_logits)
        weights = np.exp(world_logits)
        return weights / np.sum(weights)

    def save(self, path: str | Path = DEFAULT_WEIGHTS) -> None:
        np.savez(
            path,
            w1=self.params[0], b1=self.params[1], w2=self.params[2], b2=self.params[3],
            x_mean=self.x_mean, x_std=self.x_std,
            peg_oh=self.peg_oh, wall_oh=self.wall_oh, friction_oh=self.friction_oh,
            metadata=np.array(json.dumps(self.metadata)),
        )

    @classmethod
    def load(cls, path: str | Path = DEFAULT_WEIGHTS) -> "AmortizedPosterior":
        with np.load(path) as data:
            params = (data["w1"], data["b1"], data["w2"], data["b2"])
            return cls(
                params, data["x_mean"], data["x_std"],
                data["peg_oh"], data["wall_oh"], data["friction_oh"],
                json.loads(str(data["metadata"])),
            )


def _noisy_histories(grid, world_indices, rng, sensor, width):
    base = grid[world_indices].copy()
    noise = rng.normal(0.0, sensor.sigma(), size=base.shape) * sensor.mask()
    obs = base + noise
    obs[..., 0] = np.clip(obs[..., 0], 0.0, width)
    obs[..., 1] = np.maximum(0.0, obs[..., 1])
    obs[..., 2] = np.maximum(1e-6, obs[..., 2])
    timeout = base[..., 0] < 0.0
    obs[timeout] = base[timeout]
    return obs


def train_amortized(
    n_episodes: int = 10_000,
    *,
    budget: int = 8,
    seed: int = 0,
    hidden: int = 64,
    epochs: int = 30,
    batch_size: int = 256,
    lr: float = 2e-3,
    out: str | Path | None = None,
) -> tuple[AmortizedPosterior, dict]:
    from .family import enumerate_family
    from .sim import BoardSimulator

    if budget < 1:
        raise ValueError("budget must be positive")
    family = enumerate_family()
    probes = ProbeSpace().probes()[:budget]
    sim = BoardSimulator()
    sensor = SensorConfig()
    grid = sim.simulate_grid(family, probes)
    peg_oh, wall_oh, friction_oh = _slot_one_hots(family)
    peg_slot = np.argmax(peg_oh, axis=1)
    wall_slot = np.argmax(wall_oh, axis=1)
    friction_slot = np.argmax(friction_oh, axis=1)

    rng = np.random.default_rng(seed)
    # Hold out every tenth world: those histories never occur in training (A01).
    holdout = np.flatnonzero(np.arange(len(family)) % 10 == 9)
    train_worlds = np.flatnonzero(np.arange(len(family)) % 10 != 9)
    world_indices = rng.choice(train_worlds, size=n_episodes)
    obs = _noisy_histories(grid, world_indices, rng, sensor, sim.board.width)
    x = obs.reshape(n_episodes, budget * 3).copy()
    x /= np.tile(_OBS_SCALE, budget)
    x_mean = x.mean(axis=0)
    x_std = np.where(x.std(axis=0) > 1e-8, x.std(axis=0), 1.0)
    xn = (x - x_mean) / x_std

    dim_in, dim_out = budget * 3, 36
    params = [
        rng.normal(0.0, math.sqrt(2.0 / dim_in), size=(dim_in, hidden)),
        np.zeros(hidden),
        rng.normal(0.0, math.sqrt(2.0 / hidden), size=(hidden, dim_out)),
        np.zeros(dim_out),
    ]
    m = [np.zeros_like(p) for p in params]
    v = [np.zeros_like(p) for p in params]
    beta1, beta2, eps = 0.9, 0.999, 1e-8
    step = 0
    targets = world_indices
    for _ in range(epochs):
        perm = rng.permutation(n_episodes)
        for start in range(0, n_episodes, batch_size):
            idx = perm[start:start + batch_size]
            xb = xn[idx]
            yb = targets[idx]
            w1, b1, w2, b2 = params
            a1 = np.maximum(0.0, xb @ w1 + b1)
            raw_logits = a1 @ w2 + b2
            lp, lw, lf = raw_logits[:, :12], raw_logits[:, 12:24], raw_logits[:, 24:36]
            world_logits = lp @ peg_oh.T + lw @ wall_oh.T + lf @ friction_oh.T
            world_logits -= np.max(world_logits, axis=1, keepdims=True)
            probs = np.exp(world_logits)
            probs /= np.sum(probs, axis=1, keepdims=True)
            grad_world = probs
            grad_world[np.arange(len(xb)), yb] -= 1.0
            grad_world /= len(xb)
            grad_out = np.concatenate(
                (grad_world @ peg_oh, grad_world @ wall_oh, grad_world @ friction_oh), axis=1
            )
            g_w2 = a1.T @ grad_out
            g_b2 = grad_out.sum(axis=0)
            da1 = grad_out @ w2.T
            da1[a1 <= 0.0] = 0.0
            g_w1 = xb.T @ da1
            g_b1 = da1.sum(axis=0)
            grads = [g_w1, g_b1, g_w2, g_b2]
            step += 1
            for j in range(4):
                m[j] = beta1 * m[j] + (1 - beta1) * grads[j]
                v[j] = beta2 * v[j] + (1 - beta2) * grads[j] ** 2
                mhat = m[j] / (1 - beta1 ** step)
                vhat = v[j] / (1 - beta2 ** step)
                params[j] = params[j] - lr * mhat / (np.sqrt(vhat) + eps)

    model = AmortizedPosterior(
        tuple(params), x_mean, x_std, peg_oh, wall_oh, friction_oh,
        {"n_episodes": n_episodes, "budget": budget, "seed": seed, "hidden": hidden,
         "epochs": epochs, "holdout_worlds": int(len(holdout)),
         "holdout_rule": "world index % 10 == 9; never seen in training"},
    )
    report = evaluate_amortized(model, n_worlds=100, seed=seed)
    model.metadata.update(report)
    if out is not None:
        model.save(out)
    return model, report


def evaluate_amortized(model: AmortizedPosterior, n_worlds: int = 100, seed: int = 0) -> dict:
    """Compare top-1 accuracy and ECE against ExactBelief on fixed-probe episodes."""
    from .family import enumerate_family, sample_family
    from .identify import equivalence_classes
    from .loop import _candidate_belief
    from .metrics import expected_calibration_error
    from .sim import BoardSimulator

    budget = int(model.metadata["budget"])
    family = enumerate_family()
    all_probes = ProbeSpace().probes()
    probes = all_probes[:budget]
    sim = BoardSimulator()
    sensor = SensorConfig()
    full_grid = sim.simulate_grid(family, all_probes)
    groups = equivalence_classes(family, all_probes, lambda w, p: full_grid)
    class_of = {member: group for group in groups for member in group}
    grid = full_grid[:, :budget, :]
    prior = _candidate_belief(grid, probes)
    holdout = [i for i in range(len(family)) if i % 10 == 9]
    pick = np.random.default_rng((seed, 0)).choice(holdout, size=min(n_worlds, len(holdout)), replace=False)
    hidden_worlds = [family[int(i)] for i in sorted(pick)]
    n_worlds = len(hidden_worlds)

    exact_conf, exact_hits, amort_conf, amort_hits = [], [], [], []
    for i, hidden in enumerate(hidden_worlds):
        rng = np.random.default_rng((seed, i))
        belief = prior
        history = []
        for probe in probes:
            obs = sensor.corrupt(sim.run(hidden, probe), sim.board, rng)
            history.append(obs.vector())
            belief = belief.update(probe, obs, sensor)
        truth_index = family.index(hidden)
        true_class = set(class_of[truth_index])

        weights = belief.posterior()
        top = int(np.argmax(weights))
        exact_conf.append(float(weights[top]))
        exact_hits.append(top in true_class)

        q = model.posterior(np.asarray(history))
        top_q = int(np.argmax(q))
        amort_conf.append(float(q[top_q]))
        amort_hits.append(top_q in true_class)

    exact_top1 = float(np.mean(exact_hits))
    amort_top1 = float(np.mean(amort_hits))
    exact_ece = float(expected_calibration_error(np.array(exact_conf), np.array(exact_hits, float)))
    amort_ece = float(expected_calibration_error(np.array(amort_conf), np.array(amort_hits, float)))
    verdict = "winning" if (amort_top1 >= exact_top1 and amort_ece <= exact_ece) else "losing"
    return {
        "n_worlds": n_worlds,
        "exact_top1_acc": exact_top1,
        "exact_ece": exact_ece,
        "amortized_top1_acc": amort_top1,
        "amortized_ece": amort_ece,
        "verdict": verdict,
    }


def default_amortized() -> AmortizedPosterior:
    return AmortizedPosterior.load(DEFAULT_WEIGHTS)
