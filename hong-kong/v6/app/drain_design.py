"""Value of a real hydraulic reading on neighbouring drainage links.

The small-signal response map is a public exercise of the commissioning
operator. It contains neither observations nor synthetic labels. A strong
response in the map says nothing about whether a blockage actually exists.
"""

from functools import lru_cache

import numpy as np
from common import DATA
from field_match import innovations


@lru_cache(1)
def table():
    with np.load(DATA / "adaptive/drain-transfer.npz", allow_pickle=False) as z:
        ptr, idx, values, anchor = z["ptr"], z["idx"], z["values"], float(z["anchor"])
    if (
        not 0 < anchor < 1
        or values.shape != (len(idx), 3, 2)
        or ptr[-1] != len(idx)
        or ptr[0]
        or (np.diff(ptr) < 0).any()
        or not np.isfinite(values).all()
        or np.min(idx) < 0
        or np.max(idx) >= len(ptr) - 1
    ):
        raise ValueError("Invalid public response map")
    for a in (ptr, idx, values):
        a.flags.writeable = False
    return ptr, idx, values, anchor


@lru_cache(1)
def witnesses():
    """Expected pulse energy at a station before the actual lag is known."""
    ptr, src, x, _ = table()
    sensor = np.repeat(np.arange(len(ptr) - 1, dtype=np.int32), np.diff(ptr))
    power = np.zeros(len(x))
    for lag, prior in ((0, 177 / 256), (1, 61 / 256), (2, 18 / 256)):
        step = innovations()[0][lag, : 3 - lag, lag:]
        for begin in range(0, len(x), 131072):
            rows = slice(begin, begin + 131072)
            signal = np.einsum("jk,ikh->ijh", step, x[rows, : 3 - lag])
            power[rows] += np.sum(signal**2, axis=(1, 2)) * prior
    keep = power > 0.06
    return sensor[keep], src[keep], power[keep]


def design(live, z, limit):
    """Greedy blocks maximise sum of E/(T+E) over unsupported sources.

    E accumulates from all selected, responding stations. T is a design
    scale, not a detection threshold. No installation or loss rate enters.
    """
    m = len(live)
    sensor, site, power = witnesses()
    good = live[sensor] & ~live[site]
    u, v, s = sensor[good], site[good], power[good]
    base = np.zeros(m)
    base[z > 4.8] += 0.05
    ids = np.flatnonzero(live)
    base[ids] += (((ids.astype("i8") * 48271 + 73) % 2147483647) % 8191) / 8191 * 1e-6
    taken = np.zeros(m, bool)
    block = max(64, (limit + 11) // 12)
    scale = 96.0
    for left in range(0, limit, block):
        total = np.bincount(v, weights=s * taken[u], minlength=m)
        prev = scale + total[v]
        gain = scale * s / (prev * (prev + s))
        merit = np.bincount(u, weights=gain, minlength=m) + base
        merit[~live | taken] = -1.0
        size = min(block, limit - left)
        # Ties have a portable public order irrespective of NumPy SIMD.
        merit = merit.round(10)
        boundary = np.partition(merit, m - size)[m - size]
        above = np.flatnonzero(merit > boundary)
        taken[above] = True
        taken[np.flatnonzero(merit == boundary)[: size - len(above)]] = True
    return np.flatnonzero(taken).tolist()
