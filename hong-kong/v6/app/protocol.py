"""Public, hypothetical test hardware shared by the observer and the plant.

One remote instrument integrates the sum of TWO metered discharges. Both
branches contribute at every sample. A physically separate, charged follow-up
is required for every location a repair would touch. This is a controlled
synthetic experiment, not a claim about sensors installed in Hong Kong.
"""

import numpy as np
import math
from common import capacity

EXPENSE = 3.4
SURVEY = 3.6
TIMES = np.array([3.0, 6.0, 10.0])
SCHEDULE = np.array([[1.0, 0.36], [0.47, 0.98], [0.85, 0.68]])
PAIRED_SIGMA = 2.85
LOCAL_SIGMA = 3.20
RAIN_SIGMA = 2.5
MAXIMUM_VISITS = 3
RANGE = 100


def partners(z):
    # Instrument pairing is fixed by public geometry, not selected faults.
    pts = np.array([p["point"] for p in z["links"]]) * np.array([102850.0, 110730.0])
    left = set(range(len(pts)))
    out = []
    while left:
        i = left.pop()
        j = min(left, key=lambda p: (np.linalg.norm(pts[i] - pts[p]), p))
        left.remove(j)
        out.append((i, j))
    return tuple(out)


def reference(z):
    if z["mode"] == "drain":
        return np.array([capacity(e) for e in z["links"]])
    # Full-scale emitter conductance at a controlled test pressure of 25 m,
    # converted from l/s to m³/s.
    return np.full(len(z["links"]), 0.001 * 0.015 * 100 * 5 * (0.14 if z["base"] == "figure3" else 1.0))


def residual(z, site, percent, q):
    if z["mode"] == "drain":
        # Capacity test at nominal hydraulic grade. The sensor measures the
        # imbalance between clear reference inflow and residual discharge.
        actual = q * (1.0 - np.asarray(percent, dtype=float) / 100.0)
        return q - actual
    return np.asarray(percent) * (0.14 if z["base"] == "figure3" else 1.0) * 0.015 * math.sqrt(25) / 1000


def height(volume, area):
    # Integral of A(h)=A0(1+16 h) from 0 to h. The graduated column
    # widens towards its crest to fit both large and very small restrictions.
    return 1000 * (np.sqrt(1 + 32 * volume / area) - 1) / 16


def equipment(z):
    # Sized from the public hydraulic design. A proportional sampling bypass
    # caps the water routed into a measuring vessel. Nominal fall over 10s
    # is 95 mm. Unchanged noise floors of 1/1.35 mm and 3.2/1.5% apply.
    ref = reference(z)
    scale = np.clip((ref / np.median(ref)) ** 0.14, 0.88, 1.12)
    fraction = np.minimum(1, 0.0015 / ref)
    area = fraction * ref * 10 / (2.5 * scale)
    return ref, fraction, area


def component(z, rig, i, severity, side=None):
    ref, fraction, area = rig
    rate = residual(z, i, severity, ref[i]) * fraction[i]
    duration = TIMES if side is None else np.cumsum(np.diff(np.r_[0, TIMES]) * SCHEDULE[:, side])
    return np.asarray(rate)[..., None] * duration / area[i]


def pair_height(left, right):
    return height(left + right, 1.0)


def onsite(z, rig, site, severity):
    return height(component(z, rig, site, severity), 1.0)


def water_load(z):
    return sum(x["demand"] for x in z["nodes"]) * (0.20 if z["base"] == "figure3" else 1)


def costs(n):
    return round(SURVEY + max(0, n - 1) * EXPENSE, 1) if n else 0.0


def quantize(a):
    return np.round(np.asarray(a) * 10).astype(int).ravel().tolist()


def unpack(raw, n):
    if (
        not isinstance(raw, list)
        or len(raw) != n
        or any(type(v) is not int or abs(v) > 10000 for v in raw)
    ):
        raise ValueError("Invalid fixed-width observation")
    return np.asarray(raw, dtype=float) / 10
