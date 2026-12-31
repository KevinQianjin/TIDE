"""Observation schedules of the public local instrument.

Each action buys exactly three height readings and one acoustic trace.
The clock is chosen before drawing noise. Calibration, resolution and
receiver positions are unchanged. Key 0 is the original hardware.
"""

import math
import numpy as np
from protocol import TIMES, LOCAL_SIGMA, height
from route_value import VISIT

SCHEDULES = (
    TIMES,
    np.array([6.0, 8.0, 10.0]),
    np.array([7.0, 8.5, 10.0]),
    np.array([4.8, 9.6, 16.0]),
    np.array([8.0, 9.0, 10.0]),
    np.array([6.0, 12.0, 18.0]),
)


def timing(code):
    if type(code) is not int or not 0 <= code < len(SCHEDULES):
        raise ValueError("Unknown time schedule")
    return SCHEDULES[code]


def program(request):
    args = request.get("ask")
    if type(request.get("site")) is not int or request["site"] < 0 or type(args) is not list:
        raise ValueError("Invalid local request")
    if args == []:
        return 0
    if len(args) != 1 or type(args[0]) is not int or not 0 < args[0] < len(SCHEDULES):
        raise ValueError("Invalid local schedule")
    return args[0]


def response(scale, level, code):
    return height(0.0025 * scale * np.asarray(level)[..., None] * timing(code), 1.0)


def surcharge(code):
    extra = int(timing(code)[-1] - 10)
    return extra, round(VISIT * extra / 10, 2)


def contrast(scale, sigma_factor, records, minimum=None):
    """Independent samples, with a worst-case bound for rounding to 0.1 mm.

    Concatenating the measured patterns accounts for different times on
    successive visits. On the original clock this reduces to the v5 test.
    """
    v = np.concatenate([response(scale, 1.0, code) for code, _ in records])
    y = np.concatenate([sample for _, sample in records])
    nominal = LOCAL_SIGMA * sigma_factor
    length = np.linalg.norm(v)
    z = float((y @ v) / (length * nominal))
    if minimum is not None:
        # The nominal-noise gate retains the network-wide weakest branch.
        length = np.linalg.norm(np.concatenate([response(minimum, 1.0, code) for code, _ in records]))
    weak = (length - 0.05 * math.sqrt(len(v))) / nominal
    return z, min(3.0, float(weak) - 4.95)
