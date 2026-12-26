"""Evaluation metrics on completed judge-side traces."""

import numpy as np

from .contracts import EpisodeTrace


def probes_to_identify(trace: EpisodeTrace, threshold: float = 0.9) -> int:
    """First probe reaching threshold on the true class, or budget plus one."""
    indices = [str(i) for i in trace.meta["true_class"]]
    rows = trace.meta["posteriors"]
    for step, row in enumerate(rows, 1):
        if sum(row.get(i, 0.0) for i in indices) >= threshold:
            return step
    return len(rows) + 1


def counterfactual_error(predictions: np.ndarray, actuals: np.ndarray) -> float:
    """RMSE for a single channel in normalized units."""
    return float(np.sqrt(np.mean(np.square(predictions - actuals))))


def expected_calibration_error(probs: np.ndarray, hits: np.ndarray, bins: int = 10) -> float:
    """Equal-width confidence bins, with confidence one in the last bin."""
    if bins < 1 or not probs.size or probs.shape != hits.shape:
        raise ValueError("expected paired nonempty scores and a positive bin count")
    indices = np.minimum((probs * bins).astype(int), bins - 1)
    gaps = np.bincount(indices, weights=probs - hits, minlength=bins)
    return float(np.abs(gaps).sum() / len(probs))


def episode_metrics(trace: EpisodeTrace) -> list[float]:
    """Per-world scores followed by MAP confidence for cross-world calibration."""
    k = probes_to_identify(trace)
    row = trace.meta["posteriors"][-1]
    best = max(row, key=row.get)
    records = trace.meta["counterfactuals"]
    mean = np.array([r["mean"] for r in records])
    actual = np.array([r["actual"] for r in records])
    bounds = np.array([r["interval"] for r in records])
    covered = (bounds[:, :, 0] <= actual) & (actual <= bounds[:, :, 1])
    width = trace.meta["board_width"]
    speed = np.array([r["probe"]["speed"] for r in records])
    return [
        k, k <= len(trace.steps), int(best) in trace.meta["true_class"],
        counterfactual_error(mean[:, 0] / width, actual[:, 0] / width),
        counterfactual_error(mean[:, 1] / speed, actual[:, 1] / speed),
        float(covered.mean()), row[best],
    ]


def probes_to_decision(trace: EpisodeTrace, threshold: float = 0.9, *, rule=None) -> int:
    """First action-invariant step, or legacy MAP-confidence step without a rule."""
    rows = trace.meta["posteriors"]
    if rule is not None:
        weights = np.full(len(rule.utility), 1.0 / len(rule.utility))
        support = np.ones(len(weights), dtype=bool)
        if "initial_support" in trace.meta:
            support[:] = False
            support[trace.meta["initial_support"]] = True
            weights[:] = trace.meta["initial_weights"]
        if rule.can_stop(weights, possible=support):
            return 0
        for step, row in enumerate(rows, 1):
            weights.fill(0.0)
            for index, mass in row.items():
                weights[int(index)] = mass
            if rule.can_stop(weights, possible=support):
                return step
        return len(rows) + 1
    for step, row in enumerate(rows, 1):
        if row and max(row.values()) >= threshold:
            return step
    return len(rows) + 1


def change_latency(trace: EpisodeTrace) -> dict[str, int | None]:
    """Count probes from change to detection and from detection to recovery."""
    changed, detected, recovered = trace.changed_at, trace.detected_at, trace.recovered_at
    if changed is None or detected is None:
        return {"detected_after": None, "recovered_after": None}
    return {
        "detected_after": detected - changed,
        "recovered_after": None if recovered is None else recovered - detected,
    }
