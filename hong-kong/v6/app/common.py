"""Public topology, safe work area and model constants. No experiment state."""

from pathlib import Path
from functools import lru_cache
import os
import json
import tempfile
import math
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
WEB = ROOT / "web"
NATIVE = ROOT / "runtime" / "native"
WORK = ROOT / ".run"
WORK.mkdir(exist_ok=True)
for env in ("TMP", "TEMP", "TMPDIR"):
    os.environ[env] = str(WORK)
tempfile.tempdir = str(WORK)
ZONES = {}  # The Hong Kong edition has no hydraulic windows.
DT = 1
TIMES = tuple(range(0, 31, DT))


def scratch():
    return tempfile.TemporaryDirectory(prefix="h", dir=WORK, ignore_cleanup_errors=False)


@lru_cache(maxsize=128)
def zone(key):
    if key not in ZONES:
        raise ValueError("Unknown hydraulic zone")
    return json.loads((DATA / "zones" / (key + ".json")).read_bytes())


def vec(a, size, lo=0, hi=100):
    if not isinstance(a, (list, tuple, np.ndarray)) or len(a) != size:
        raise ValueError("Unexpected observation width")
    x = np.asarray(a, dtype=float)
    if x.shape != (size,) or not np.all(np.isfinite(x)) or np.min(x) < lo or np.max(x) > hi:
        raise ValueError("Measurement outside its bounds")
    return x


def simple(a, places=3):
    return np.asarray(a, dtype=float).round(places).tolist()


def finite(v, low, high):
    if (
        not isinstance(v, (int, float))
        or isinstance(v, bool)
        or not math.isfinite(v)
        or v < low
        or v > high
    ):
        raise ValueError("Invalid number")
    return float(v)


def leak_coefficient(level):
    """Scenario leak opening proxy, l/s per sqrt(m). Zero is always closed."""
    return np.asarray(level) * 0.015


def capacity(e):
    """Manning full-pipe reference, m^3/s. The actual routing uses SWMM."""
    d = e["d"] / 1000
    return (
        math.pi
        * d
        * d
        / 4
        * (d / 4) ** (2 / 3)
        * math.sqrt(max(0.0005, (e["u"] - e["v"]) / e["l"]))
        / 0.013
    )
