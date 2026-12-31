"""Portable directional GraphSAGE for ranking unmeasured links only."""

from functools import lru_cache
import numpy as np
from common import DATA
from adaptive_meter import graph
from graph_ops import gather
from hydraulic_rank import EDGES, features, LAYERS
from selection import topology


def vector(mode, obs, live):
    ids, lag, grade, signals, _ = obs
    if not live[ids].all():
        raise ValueError("Invalid hydraulic support")
    x = features(mode, obs)
    # De-duplicate buffered epochs. Neither the true sensor setting nor any
    # simulated loss, count or label is a feature of this network.
    unique = np.arange(3)[None, :] >= lag[:, None]
    avg = np.einsum("ij,ijh->ih", unique, signals) * grade[:, None] / (3 - lag[:, None])
    end = signals[:, -1, :] * grade[:, None]
    dynamics = (signals[:, -1, :] - signals[:, 0, :]) * grade[:, None]
    strength = np.linalg.norm(avg, axis=1)
    n = len(x)
    signal = np.zeros(n, "f4")
    signal[ids] = np.arcsinh(strength)
    f = np.zeros((n, 10), "f4")
    f[:, 0] = live
    f[ids, 1:7] = np.arcsinh(np.column_stack([avg, end, dynamics])) * 0.32
    f[:, 7] = signal * 0.4
    f[ids, 8] = np.clip((strength - 2.0) * 0.2, 0.0, 1.0)
    f[ids, 9] = 1 - lag * 0.5
    g = graph(mode)
    cols = [x, f]
    # Peak and mean over each direction have different meanings at forks.
    for key in EDGES:
        ptr = g[key + "Ptr"]
        idx = g[key + "Idx"]
        active = np.flatnonzero(np.diff(ptr))
        local = np.zeros((n, 2), "f4")
        if len(active):
            local[active, 0] = np.maximum.reduceat(signal[idx], ptr[active]) * 0.4
            local[active, 1] = (
                np.add.reduceat(live[idx].astype("f4"), ptr[active]) / np.diff(ptr)[active]
            )
        cols.append(local)
    return np.concatenate(cols, axis=1)


def near_signal(mode, obs):
    """Training weight for observable connected neighbourhoods."""
    ids, lag, quality, readings, _ = obs
    _, _, _, source, target = topology(mode)
    strength = np.zeros(len(graph(mode)["head"]), dtype="f4")
    strength[ids] = np.linalg.norm(readings.mean(1), axis=1) * quality
    for _ in range(3):
        np.maximum.at(strength, source, strength[target])
    return strength


@lru_cache(2)
def model(mode):
    if mode not in ("supply", "drain"):
        raise ValueError("Unknown network")
    with np.load(DATA / "adaptive" / (mode + "-selection.npz"), allow_pickle=False) as f:
        return dict(f)


def predict(mode, x, weights=None):
    w = model(mode) if weights is None else weights
    for j in range(LAYERS + 1):
        if j:
            x = gather(x, graph(mode), EDGES)
        x = x @ w[f"w{j}"] + w[f"b{j}"]
        x = np.maximum(x, 0.1 * x)
    z = (x @ w["out"] + w["bias"]).ravel()
    if not np.isfinite(z).all():
        raise ValueError("Graph output")
    return z
