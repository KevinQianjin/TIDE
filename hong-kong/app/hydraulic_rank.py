"""Public telemetry layout and NumPy inference for the learned graph ranker.
No inspection is confirmed by the ranker. Only new local evidence is used by
the exact confirmation model. Missing stations do not contribute zeros as data.
"""

from functools import lru_cache
import numpy as np
from common import DATA
from graph_ops import gather
from adaptive_meter import graph
from city_map import arrays, mode_name

COVERAGES = (5, 10, 20, 50)
OUTAGES = (0, 10, 20, 30)
WIDTH = 12
EDGES = ("up", "down", "side")
LAYERS = 3


@lru_cache(maxsize=2)
def thresholds(mode):
    d = arrays(mode)
    if mode == "supply":
        a = 0.017 + 0.000035 * d["diameter"]
        b = 0.027 + 0.000003 * d["diameter"] ** 1.65
    else:
        a = 0.006 + 0.003 * d["height"]
        b = 0.09 + 0.007 * d["cap"] * 1000.0
    return np.stack([a, b], axis=1).astype("f4")


def decode(raw, mode):
    n = len(arrays(mode)["a"])
    if isinstance(raw, list):
        if (
            len(raw) % WIDTH
            or len(raw) > WIDTH * n
            or any(type(v) is not int or abs(v) > 2000000 for v in raw)
        ):
            raise ValueError("Invalid telemetry")
    a = np.asarray(raw)
    if a.dtype.kind not in "iu" or a.size % WIDTH or a.size > WIDTH * n:
        raise ValueError("Invalid telemetry")
    a = a.reshape(-1, WIDTH)
    if (
        np.any(a > 2000000)
        or np.any(a.astype("i8") < -2000000)
        or np.any(a[:, 9:] < 0)
        or np.any(a[:, 9:] > 2200)
    ):
        raise ValueError("Telemetry outside instrument range")
    i = a[:, 0].astype("i4")
    if len(i) == 0 or i.min() < 0 or i.max() >= n or (np.diff(i) <= 0).any():
        raise ValueError("Invalid station index")
    if a[:, 1].min() < 0 or a[:, 1].max() > 2 or a[:, 2].min() < 1 or a[:, 2].max() > 100:
        raise ValueError("Invalid delay or sensor grade")
    v = a[:, 3:9].reshape(-1, 3, 2).astype("f4") * 0.001
    # Channels are commissioned change readings in mm or millilitres/sec.
    delta = v / thresholds(mode)[i, None, :]
    return i, a[:, 1].astype("f4"), a[:, 2].astype("f4") * 0.01, delta, a[:, 9:].astype("f4") * 0.1


@lru_cache(maxsize=2)
def static(mode):
    g = graph(mode)
    d = arrays(mode)
    a, b = g["head"], g["tail"]
    if mode == "supply":
        slope = (d["elevation"][a] - d["elevation"][b]) / d["length"]
        volume = d["diameter"] ** 2 * d["length"] * 0.000001
    else:
        slope = d["slope"]
        volume = d["gross"]
    h = np.stack(
        [
            np.log(d["length"].clip(0.01)),
            np.log(g["diam"].clip(0.01)),
            np.arcsinh(50 * slope),
            np.log1p(volume),
            np.log1p(g["distance"]),
            (d["ground"][a] + d["ground"][b]) * 0.5,
            *[np.log1p(np.diff(g[k + "Ptr"])) for k in EDGES],
        ],
        axis=1,
    )
    h = (h - h.mean(0)) / h.std(0).clip(0.02)
    return np.clip(h, -4, 4).astype("f4")


def features(mode, obs):
    ids, lag, quality, data, weather = obs
    n = len(static(mode))
    layout = graph(mode)
    f = np.zeros((n, 13), "f4")
    f[ids, 0] = 1.0
    f[ids, 1] = lag * 0.5
    f[ids, 2] = quality
    filtered = np.arcsinh(data) * 0.4
    f[ids, 3:9] = filtered.reshape(-1, 6)
    f[ids, 9:11] = np.abs(filtered.mean(1))
    f[ids, 11:13] = np.abs(filtered[:, 2] - filtered[:, 0])
    # Aggregate only observed stations. Transfer no negative labels to
    # completely uninstrumented catchments. No administrative cut-offs.
    stat = np.linalg.norm(data.mean(1), axis=1) * quality
    active = np.arcsinh(np.maximum(0, stat - 1.4)) * 0.5
    cols = [static(mode), f]
    for key in ("group", "zone"):
        tags = layout[key]
        group = tags[ids]
        total = np.bincount(tags)
        seen = np.bincount(group, minlength=len(total))
        agg = np.bincount(group, weights=active, minlength=len(total)) / np.maximum(seen, 1)
        peak = np.zeros(len(total), "f4")
        np.maximum.at(peak, group, active)
        cols.append(np.stack([seen / total, agg, peak], axis=1).astype("f4")[tags])
    return np.concatenate(cols, axis=1).clip(-6, 6)


@lru_cache(maxsize=2)
def edge_plan(mode):
    out = []
    layout = graph(mode)
    for name in EDGES:
        ptr = layout[name + "Ptr"]
        nonempty = np.flatnonzero(np.diff(ptr))
        starts = ptr[nonempty]
        sizes = np.diff(ptr)[nonempty].astype("f4")[:, None]
        out.append((nonempty, starts, sizes, layout[name + "Idx"]))
    return out


def aggregate(mode, x):
    cols = [x]
    for valid, starts, sizes, other in edge_plan(mode):
        msg = np.zeros_like(x)
        if len(starts):
            msg[valid] = np.add.reduceat(x[other], starts, axis=0) / sizes
        cols.append(msg)
    return np.concatenate(cols, axis=1)


@lru_cache(maxsize=2)
def parameters(mode):
    with np.load(DATA / "adaptive" / (mode_name(mode) + "-gnn.npz"), allow_pickle=False) as f:
        return dict(f)


def rank(mode, obs, weights=None, local_only=False):
    h = features(mode, obs)
    params = parameters(mode) if weights is None else weights
    for layer in range(LAYERS + 1):
        if layer:
            h = np.tile(h, (1, 4)) if local_only else gather(h, graph(mode), EDGES)
        h = h @ params[f"w{layer}"] + params[f"b{layer}"]
        h = np.maximum(h, h * 0.1)
    y = (h @ params["out"] + params["bias"]).ravel()
    if not np.isfinite(y).all():
        raise ValueError("Invalid graph inference")
    return y


def rain_surface(mode, obs):
    ids, _, _, _, readings = obs
    if mode == "supply":
        # No demand-band code is transmitted.
        return np.asarray([np.clip(np.median(readings.mean(1)), 65.0, 140.0)])
    xy = arrays(mode + "_survey")["mid"]
    rates = readings.mean(1).clip(0, 220)
    rates[rates < 3.3] = 0.0
    # Fill an empty cell only from successively wider local observations.
    # A small rain cell can be unidentifiable below this station spacing.
    out = np.full(len(xy), float(np.median(rates)))
    for spacing in (3200, 800, 200, 50):
        uv = (xy - xy.min(0)) / spacing
        cell = uv.astype("i4")
        xyf = uv - cell
        stride = cell[:, 0].max() + 2
        idx = cell[:, 0] + stride * cell[:, 1]
        weights = np.zeros(len(xy))
        totals = np.zeros(len(xy))
        for x in (0, 1):
            for y in (0, 1):
                key = idx + x + y * stride
                coef = np.abs(1 - x - xyf[:, 0]) * np.abs(1 - y - xyf[:, 1])
                selected = key[ids]
                w = np.bincount(selected, weights=coef[ids], minlength=key.max() + 1)
                a = np.bincount(selected, weights=coef[ids] * rates, minlength=key.max() + 1)
                weights += coef * w[key]
                totals += coef * a[key]
        ok = weights > 0.01
        out[ok] = (totals[ok] + 0.25 * out[ok]) / (weights[ok] + 0.25)
    out[ids] = 0.35 * rates + 0.65 * out[ids]
    out[out < 1.5] = 0.0
    return out
