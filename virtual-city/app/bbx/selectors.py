"""Experiment selectors. Owner: opencode seat O. Rung R-05 (plus R-19 cost-aware).

Every selector has `.name` and `.select(belief, probes, sensor, predictor) -> Selection`.
The rationale dict is shown to the judge, so it must carry the number that drove the choice,
e.g. {"criterion": "eig", "expected_info_bits": 0.41, "expected_entropy_after": 2.10}.
"""

from __future__ import annotations

from typing import Sequence

import numpy as np

from .contracts import Belief, Predictor, Probe, Selection, SensorConfig


def _entropy_bits(probs: np.ndarray) -> float:
    """Shannon entropy in bits, with 0 * log2(0) = 0."""
    nz = probs > 0.0
    if not np.any(nz):
        return 0.0
    return float(-np.sum(probs[nz] * np.log2(probs[nz])))


def _predictions(
    belief: Belief,
    probes: Sequence[Probe],
    predictor: Predictor,
) -> np.ndarray:
    """Return the predictor grid (W, P, 3) for the belief's worlds and probes."""
    probe_list = list(probes)
    n_worlds = len(belief.worlds)
    raw = np.asarray(predictor(belief.worlds, probe_list), dtype=np.float64)
    expected = (n_worlds, len(probe_list), 3)
    if raw.shape != expected:
        raise ValueError(f"predictor returned shape {raw.shape}, expected {expected}")
    return raw


class DecisionStopRule:
    """Stop when every observationally distinct world class favors one action.

    An action is a public launch probe. Its utility is the ball's exit speed,
    with timeouts worth zero. Worlds with identical outcomes for every allowed
    probe cannot be separated by any observation, even with sensor noise.
    Within each such class, the posterior ratios are fixed. If every class
    with mathematical support favors the same action, no further probe can
    change it. Rounded posterior zeros are not evidence of impossibility.
    """

    def __init__(self, predictions: np.ndarray) -> None:
        grid = np.asarray(predictions, dtype=np.float64)
        if grid.ndim != 3 or grid.shape[2] != 3 or not np.isfinite(grid).all():
            raise ValueError("expected finite (worlds, probes, 3) predictions")
        self.utility = grid[:, :, 1].copy()
        self.utility[grid[:, :, 0] < 0] = 0.0
        _, self.classes = np.unique(grid.reshape(len(grid), -1), axis=0, return_inverse=True)
        _, representatives = np.unique(self.classes, return_index=True)
        self.class_actions = np.argmax(self.utility[representatives], axis=1)

    def action(self, posterior: np.ndarray) -> int:
        weights = np.asarray(posterior, dtype=np.float64)
        if weights.shape != (len(self.utility),) or np.any(weights < 0) or not np.isfinite(weights).all() or weights.sum() <= 0:
            raise ValueError("posterior must have one nonnegative mass per world")
        return int(np.argmax(weights @ self.utility))

    def can_stop(self, posterior: np.ndarray, *, possible: np.ndarray | None = None) -> bool:
        weights = np.asarray(posterior, dtype=np.float64)
        chosen = self.action(weights)
        support = np.ones(len(weights), dtype=bool) if possible is None else np.asarray(possible, dtype=bool)
        if support.shape != weights.shape or not np.any(support):
            raise ValueError("possible mask must select at least one world")
        return bool(np.all(self.class_actions[np.unique(self.classes[support])] == chosen))


class RandomSelector:
    """Baseline: uniform over the probe space (seeded). R-05."""

    name = "random"

    def __init__(self, seed: int = 0) -> None:
        self.seed = int(seed)
        self._rng = np.random.default_rng(self.seed)

    def select(self, belief, probes: Sequence[Probe], sensor: SensorConfig, predictor) -> Selection:
        probe_list = list(probes)
        if not probe_list:
            raise ValueError("no probes to choose from")
        idx = int(self._rng.integers(0, len(probe_list)))
        return Selection(
            probe=probe_list[idx],
            rationale={
                "criterion": "random",
                "entropy_before": float(belief.entropy()),
            },
        )


class MaxDisagreementSelector:
    """Baseline: the probe on which the current posterior's predictions disagree most. R-05.

    Scores each probe by the posterior-weighted standard deviation of its `exit_x`
    prediction: sqrt(sum_i p_i * (x_i - sum_j p_j x_j)^2).
    """

    name = "disagreement"

    def select(self, belief, probes: Sequence[Probe], sensor: SensorConfig, predictor) -> Selection:
        probe_list = list(probes)
        if not probe_list:
            raise ValueError("no probes to choose from")
        p = np.asarray(belief.posterior(), dtype=np.float64)
        preds = _predictions(belief, probe_list, predictor)
        exit_x = preds[:, :, 0]  # (W, P)
        mean_x = p @ exit_x  # (P,)
        centred = exit_x - mean_x[None, :]
        variance = p @ (centred * centred)
        spread_x = np.sqrt(np.maximum(variance, 0.0))
        best = int(np.argmax(spread_x))
        return Selection(
            probe=probe_list[best],
            rationale={
                "criterion": "disagreement",
                "spread_x": float(spread_x[best]),
                "entropy_before": float(belief.entropy()),
            },
        )


class ExpectedInfoGainSelector:
    """Ours: argmax_a E_w[ H(belief) - H(belief | y_a) ] over the posterior. R-05.

    EIG(a) = H(p) - sum_i p_i * H(p(. | y_i)), where y_i is world i's noiseless
    prediction for probe a on the masked channels. This is exact in the noiseless
    limit and an approximation under sensor noise: conditional posteriors are computed
    with the supplied Gaussian sensor model evaluated at y_i.
    """

    name = "eig"

    def select(self, belief, probes: Sequence[Probe], sensor: SensorConfig, predictor) -> Selection:
        probe_list = list(probes)
        if not probe_list:
            raise ValueError("no probes to choose from")

        p = np.asarray(belief.posterior(), dtype=np.float64)
        h_before = float(belief.entropy())
        preds = _predictions(belief, probe_list, predictor)

        mask = sensor.mask()
        sigma = sensor.sigma()[mask]
        n_worlds = len(p)
        active = p > 0.0
        log_p = np.full(n_worlds, -np.inf, dtype=np.float64)
        log_p[active] = np.log(p[active])
        no_channels = not bool(np.any(mask))

        best_idx = 0
        best_eig = -np.inf
        best_after = h_before

        for pi in range(len(probe_list)):
            if no_channels:
                expected_after = h_before
                eig = 0.0
            else:
                # Scale predictions on observed channels: d2[i, j] = ||z_i - z_j||^2.
                z = preds[:, pi, :][:, mask] / sigma[None, :]  # (W, K)
                diff = z[:, None, :] - z[None, :, :]  # (W, W, K)
                d2 = np.sum(diff * diff, axis=-1)
                logits = log_p[None, :] - 0.5 * d2  # (W, W), rows are y_i

                rows = logits[active]
                row_max = np.max(rows, axis=1, keepdims=True)
                q = np.exp(rows - row_max)
                q /= np.sum(q, axis=1, keepdims=True)
                nz = q > 0.0
                log_q = np.zeros_like(q)
                log_q[nz] = np.log2(q[nz])
                entropies = -np.sum(q * log_q, axis=1)
                expected_after = float(np.sum(p[active] * entropies))
                eig = float(max(0.0, h_before - expected_after))

            if eig > best_eig:
                best_eig = eig
                best_idx = pi
                best_after = expected_after

        return Selection(
            probe=probe_list[best_idx],
            rationale={
                "criterion": "eig",
                "expected_info_bits": float(best_eig),
                "expected_entropy_after": float(best_after),
            },
        )


class ExpectedInfoGainPerCostSelector:
    """Cost-aware EIG selector: argmax_a EIG(a) / cost(a). R-19.

    Without a contract probe-cost field (heterogeneous costs are parked as R-42),
    the default cost is 1.0 per probe, so this reduces to EIG with an explicit
    cost/value rationale. Pass a number or a ``probe -> cost`` callable to price
    probes differently.
    """

    name = "eig_per_cost"

    def __init__(self, cost=1.0) -> None:
        self.cost = cost

    def _cost(self, probe: Probe) -> float:
        value = float(self.cost(probe)) if callable(self.cost) else float(self.cost)
        if value <= 0.0:
            raise ValueError("probe cost must be positive")
        return value

    def select(self, belief, probes: Sequence[Probe], sensor: SensorConfig, predictor) -> Selection:
        probe_list = list(probes)
        if not probe_list:
            raise ValueError("no probes to choose from")
        p = np.asarray(belief.posterior(), dtype=np.float64)
        h_before = float(belief.entropy())
        preds = _predictions(belief, probe_list, predictor)
        mask = sensor.mask()
        sigma = sensor.sigma()[mask]
        n_worlds = len(p)
        active = p > 0.0
        log_p = np.full(n_worlds, -np.inf, dtype=np.float64)
        log_p[active] = np.log(p[active])
        no_channels = not bool(np.any(mask))

        best_idx = 0
        best_score = -np.inf
        best_eig = 0.0
        best_after = h_before
        best_cost = 1.0
        for pi, probe in enumerate(probe_list):
            if no_channels:
                expected_after = h_before
                eig = 0.0
            else:
                z = preds[:, pi, :][:, mask] / sigma[None, :]
                diff = z[:, None, :] - z[None, :, :]
                d2 = np.sum(diff * diff, axis=-1)
                logits = log_p[None, :] - 0.5 * d2
                rows = logits[active]
                row_max = np.max(rows, axis=1, keepdims=True)
                q = np.exp(rows - row_max)
                q /= np.sum(q, axis=1, keepdims=True)
                nz = q > 0.0
                log_q = np.zeros_like(q)
                log_q[nz] = np.log2(q[nz])
                entropies = -np.sum(q * log_q, axis=1)
                expected_after = float(np.sum(p[active] * entropies))
                eig = float(max(0.0, h_before - expected_after))
            cost = self._cost(probe)
            score = eig / cost
            if score > best_score:
                best_score = score
                best_idx = pi
                best_eig = eig
                best_after = expected_after
                best_cost = cost

        return Selection(
            probe=probe_list[best_idx],
            rationale={
                "criterion": "eig_per_cost",
                "expected_info_bits": float(best_eig),
                "expected_entropy_after": float(best_after),
                "cost": float(best_cost),
                "info_per_cost": float(best_score),
            },
        )
