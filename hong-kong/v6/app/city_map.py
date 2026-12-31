"""Metric conversion, district catalogue and spatial matching. No window IDs."""

from __future__ import annotations
import gzip
import json
from functools import lru_cache
import numpy as np
from common import DATA, finite

CITY = DATA / "city"
PARAMS = json.loads((CITY / "projection.json").read_bytes())
X, Y, W, H = PARAMS["grid"]
MAX_SITES = 96
MODES = ("drain", "supply")


def basis(a):
    x, y = np.moveaxis(a, -1, 0)
    return np.stack([np.ones_like(x), x, y, x * x, x * y, y * y, x**3, x * x * y, x * y * y, y**3], -1)


def east(point):
    return np.asarray(PARAMS["origin"]) + basis(np.asarray(point) - PARAMS["geo"]) @ np.array(
        PARAMS["inv"]
    )


def degrees(xy):
    return np.asarray(PARAMS["geo"]) + basis((np.asarray(xy) - PARAMS["origin"]) * 0.0001) @ np.array(
        PARAMS["fwd"]
    )


RINGS = tuple(np.array(r) for r in PARAMS["boundary"])


def segment_distance(point, u, v):
    direction = v - u
    w = np.clip(
        ((point - u) * direction).sum(1) / np.maximum((direction * direction).sum(1), 1e-12), 0, 1
    )
    err = point - u - direction * w[:, None]
    return (err * err).sum(1), w


def inside(point):
    x, y = point
    state = False
    for ring in RINGS:
        u, v = ring[:-1], ring[1:]
        if np.min(segment_distance(point, u, v)[0]) <= 0.25:
            return True
        xa, ya = u.T
        xb, yb = v.T
        mask = (ya > y) != (yb > y)
        if np.count_nonzero((xa[mask] + (xb - xa)[mask] * (y - ya)[mask] / (yb - ya)[mask]) > x) % 2:
            state = not state
    return state


def pin(point):
    if not isinstance(point, (tuple, list)) or len(point) != 2:
        raise ValueError("Expected longitude and latitude")
    p = east([finite(point[0], 113.7, 114.6), finite(point[1], 22.1, 22.61)])
    if not inside(p):
        raise ValueError("Location outside Hong Kong")
    return p


def mode_name(mode):
    if mode not in MODES:
        raise ValueError("Unknown district network")
    return mode


@lru_cache(maxsize=6)
def arrays(key):
    if key not in ("supply", "drain", "drain_survey", "supply_survey", "terrain", "basins"):
        raise ValueError("Unknown catalogue")
    with np.load(CITY / (key + ".npz"), allow_pickle=False) as src:
        out = dict(src)
    for a in out.values():
        a.flags.writeable = False
    return out


@lru_cache(maxsize=2)
def catalogue(mode):
    with gzip.open(CITY / (mode_name(mode) + ".json.gz")) as f:
        return json.load(f)


@lru_cache(maxsize=2)
def spatial(mode):
    with np.load(CITY / (mode_name(mode) + "_spatial.npz"), allow_pickle=False) as deck:
        grid = dict(deck)
    for a in grid.values():
        a.flags.writeable = False
    return grid


def geometry(mode):
    d = spatial(mode)
    return d["u"], d["v"], d["ix"], d["start"]


def match(mode, xy, exclude=()):
    """Exact nearest segment. Every segment is in all cells touched by its bounding
    box. A result closer than the search radius cannot lose to an unvisited cell.
    """
    tab = spatial(mode)
    u, v, index, _ = geometry(mode)
    cell, cols, rows = map(int, tab["size"])
    x, y = xy[0] - X, Y - xy[1]
    skip = np.array(exclude, dtype="i")
    radius = cell / 2.0
    off = tab["offset"]
    while True:
        bx = int(np.clip(np.floor((x - radius) / cell), 0, cols - 1))
        ex = int(np.clip(np.floor((x + radius) / cell), 0, cols - 1)) + 1
        by = int(np.clip(np.floor((y - radius) / cell), 0, rows - 1))
        ey = int(np.clip(np.floor((y + radius) / cell), 0, rows - 1)) + 1
        bounds = (bx, ex, by, ey) == (0, cols, 0, rows)
        if bounds:
            hit = np.arange(len(index))
        else:
            hit = np.unique(
                np.concatenate(
                    [tab["keys"][off[k + bx] : off[k + ex]] for k in range(by * cols, ey * cols, cols)]
                )
            )
        if skip.size:
            hit = hit[~np.isin(index[hit], skip)]
        if hit.size:
            d, w = segment_distance(xy, u[hit], v[hit])
            j = int(d.argmin())
            if bounds or d[j] <= radius * radius:
                k = hit[j]
                return int(index[k]), float(np.sqrt(d[j])), u[k] + (v[k] - u[k]) * w[j]
        if bounds:
            raise ValueError("No available host")
        radius *= 2


def lateral(mode, i, xy):
    """Project a service coordinate onto its conduit, preserving the lateral distance."""
    u, v, _, start = geometry(mode)
    a, b = start[i : i + 2]
    u, v = u[a:b], v[a:b]
    d, w = segment_distance(xy, u, v)
    j = d.argmin()
    ml = np.linalg.norm(v - u, axis=1)
    f = (ml[:j].sum() + ml[j] * w[j]) / max(ml.sum(), 1e-8)
    return float(np.sqrt(d[j])), float(np.clip(f, 0.005, 0.995)), u[j] + (v[j] - u[j]) * w[j]


def cell(xy):
    """Closest 5 m exchange cell. Water beyond the bank stays a receiver."""
    flags = arrays("terrain")["flags"]
    x, y = xy
    a = int(np.clip(round((Y - y) / 5), 1, H - 2))
    b = int(np.clip(round((x - X) / 5), 1, W - 2))
    if flags[a, b] & 5:
        u = max(1, b - 10)
        v = max(1, a - 10)
        j, i = np.nonzero(flags[v : a + 11, u : b + 11] & 5 == 0)
        if len(j):
            j += v
            i += u
            k = np.argmin((j - a) ** 2 + (i - b) ** 2)
            if not (flags[a, b] & 4) or (j[k] - a) ** 2 + (i[k] - b) ** 2 <= 9:
                a, b = j[k], i[k]
    return int(a * W + b)
