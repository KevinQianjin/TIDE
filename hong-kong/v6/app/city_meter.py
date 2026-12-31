"""Public response of a simulated paired water-column array.
No physical field deployment of this equipment is implied.
"""

from functools import lru_cache
import numpy as np
from protocol import TIMES, SCHEDULE, height
from city_map import mode_name, arrays

# 10 s on each side, exchanged gate durations for the second challenge.
DURATION = np.cumsum(np.diff(np.r_[0.0, TIMES])[:, None] * SCHEDULE, axis=0).T
PULSE_C = 1.48  # m/ms, idealised fluid pulse in the synthetic locator
SPAN = 4000.0
RECEIVERS = np.array([[-1, 0], [1, 0], [0, -1], [0, 1]], float) * SPAN
SIGMA_MS = 1.6
COST_STATION = 3.6
COST_VISIT = 3.4
COST_TRACE = 1.2


@lru_cache(maxsize=2)
def design(mode):
    p = arrays(mode_name(mode) + "_survey")
    pairs = p["pairs"]
    scales = np.r_[p["scale"], 0.0][pairs]
    # [station, branch, sweep, sample]
    coeff = 0.0025 * scales[:, :, None, None] * np.stack((DURATION, DURATION[::-1]), axis=1)
    return pairs, coeff, p["scale"], p["mid"]


def direct(scale, level):
    return height(0.0025 * scale * np.asarray(level)[..., None] * TIMES, 1.0)


def locate(ms):
    r2 = (ms * PULSE_C) ** 2
    return (r2[::2] - r2[1::2]) / (4 * SPAN)
