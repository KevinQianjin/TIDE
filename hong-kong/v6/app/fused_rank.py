"""CPU inference for the offline-fitted acquisition ensemble.

The returned units order candidate visits. They may not update a posterior.
"""

from functools import lru_cache
import numpy as np
from common import DATA


@lru_cache(2)
def weights(mode):
    if mode not in ("supply", "drain"):
        raise ValueError("Unknown network")
    with np.load(DATA / "adaptive" / (mode + "-priority.npz"), allow_pickle=False) as f:
        return dict(f)


def evaluate(mode, features, params=None):
    w = weights(mode) if params is None else params
    if features.ndim != 2 or features.shape[1] != 20 or not np.isfinite(features).all():
        raise ValueError("Invalid proposal features")
    x = np.clip((features - w["center"]) * w["scale"], -7.0, 7.0)
    votes = []
    for j in range(len(w["b0"])):
        a = x @ w["w0"][j] + w["b0"][j]
        b = np.maximum(a, 0.13 * a) @ w["w1"][j] + w["b1"][j]
        votes.append((np.maximum(b, 0.13 * b) @ w["w2"][j] + w["b2"][j]).ravel())
    score = np.mean(votes, axis=0)
    if not np.isfinite(score).all():
        raise ValueError("Non-finite priority")
    return score
