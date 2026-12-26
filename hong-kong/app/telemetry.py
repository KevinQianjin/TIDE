"""Synthetic sparse field deployment. Inputs are solver differences, never site labels."""

from functools import lru_cache
import numpy as np
from adaptive_meter import graph
from hydraulic_rank import thresholds, COVERAGES, OUTAGES, WIDTH


@lru_cache(maxsize=2)
def deployment(mode):
    # Same installed order for every case. Bias toward fork and collector
    # locations, with a nonzero probability of serving small isolated zones.
    g = graph(mode)
    rng = np.random.default_rng(507311 if mode == "supply" else 821089)
    deg = np.diff(g["edgePtr"])
    priority = 1.0 + 0.21 * np.minimum(6, deg) + 0.35 * (g["distance"] < 0.01)
    return np.argsort(rng.exponential(size=len(deg)) / priority)


def install(mode, coverage, offline, seed, rotate=False):
    if (
        type(coverage) is not int
        or coverage not in COVERAGES
        or type(offline) is not int
        or offline not in OUTAGES
    ):
        raise ValueError("Unknown field deployment")
    rng = np.random.default_rng(seed)
    order = deployment(mode)
    n = round(len(order) * coverage / 100)
    size = n - round(n * offline / 100)
    nodes = order[:n] if not rotate else rng.choice(len(order), n, replace=False)
    return np.sort(rng.choice(nodes, size, replace=False)), n


def observe(mode, signal, env, ids, seed):
    # Errors are sampled solely from the instrument layout, independent of
    # where simulated changes occur. The model sees neither hidden geometry nor
    # the nominal flow trace, which might encode a modified commissioning deck.
    rng = np.random.default_rng(seed)
    count = len(ids)
    lag = rng.choice(3, count, p=[0.69, 0.24, 0.07])
    grade = rng.integers(58, 101, count)
    slot = np.maximum(0, np.arange(3)[None, :] - lag[:, None])
    physical = signal[slot, ids[:, None]].astype(float)
    common = rng.normal(0, 0.42, (count, 1, 2))
    drift = rng.normal(0, 0.21, (count, 1, 2)) * np.arange(3)[None, :, None]
    random = rng.normal(0, 0.77, (count, 3, 2))
    age = (100.0 / grade)[:, None, None]
    bias = rng.normal(0, 0.026, (count, 1, 2))
    noise = thresholds(mode)[ids, None, :] * (1.0 + 0.08 * np.arange(3)[None, :, None]) * age
    # Buffered readings repeat the *same* measurement, not a fresh draw.
    more = np.arange(count)[:, None]
    # The physical series above was indexed by slot; use the matching
    # time-indexed noise as well so a duplicate never adds information.
    value = physical * (1.0 + bias) + (noise * (common + drift + random))[more, slot]
    due = np.asarray(env, float)
    if mode == "drain":
        weather = due[ids, None] + rng.normal(0, 2.5, (count, 3))
    else:
        weather = due[0] + rng.normal(0, 1.8, (count, 3))
    frame = np.zeros((count, WIDTH), dtype=np.int32)
    frame[:, 0] = ids
    frame[:, 1] = lag
    frame[:, 2] = grade
    frame[:, 3:9] = np.rint(value.reshape(count, 6) * 1000.0).clip(-1999999, 1999999).astype("i4")
    frame[:, 9:] = np.rint(10 * weather.clip(0, 220)).astype("i4")
    return frame.ravel()
