"""Vectorised explicit routing. The network and rating table match the public lab.

SI units, one second per step. Step k is the end of (k-1,k]. The pump uses a
separate surface ledger. This deliberately does not solve a surcharged backwater
problem, or model rainfall over an actual district.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path

import numpy as np
from .rainfall import RainEstimate

SPEC = json.loads(Path(__file__).with_name("network.json").read_bytes())
N = 12
CLEAR = N
START = 180
LIMIT = 120
HORIZON = 1800
TIMES = (0, 300, 600, 900, 1800)
FINAL = START + LIMIT + HORIZON
SEVERITIES = tuple(range(35, 91, 5))
# Every profile is public. An observation is never allowed to sample a future time.
RAIN = (
    ((0, 90), (360, 110), (720, 104), (1260, 74), (1740, 35), (2040, 0)),
    ((0, 72), (420, 122), (810, 78), (1260, 50), (1500, 12), (1740, 0)),
    ((0, 108), (330, 85), (570, 32), (960, 115), (1510, 66), (1860, 0)),
    ((0, 80), (360, 88), (600, 47), (930, 20), (1170, 0)),
    ((0, 96), (375, 118), (970, 92), (1500, 84), (1920, 28)),
    ((0, 68), (320, 78), (830, 104), (1210, 126), (1700, 82), (2050, 0)),
    ((0, 115), (460, 94), (900, 34), (1340, 0)),
    ((0, 85), (510, 95), (990, 56), (1320, 82), (1690, 68), (1900, 0)),
)


@dataclass(frozen=True, slots=True)
class Pulse:
    """Operator-defined eight-minute storm. Kept inside the service simulator."""
    intensity: int
    centre: int = CLEAR
    # Optional full set of stationary cells. The focused cell is an editing
    # cursor only. Selecting it does not change rainfall over the catchments.
    cells: tuple[tuple[int,int], ...] = ()
    origins: tuple[tuple[int,int,int], ...] = ()

    def __post_init__(self):
        if type(self.intensity) is not int or not 0 <= self.intensity <= 180:
            raise ValueError("Invalid rainfall")
        if type(self.centre) is not int or not 0 <= self.centre <= CLEAR:
            raise ValueError("Invalid rainfall centre")

        if type(self.cells) is not tuple or len(self.cells)>N:
            raise ValueError("Invalid rainfall cells")
        seen=set()
        for k,value in self.cells:
            if type(k) is not int or not 0<=k<N or k in seen:
                raise ValueError("Invalid or repeated storm centre")
            if type(value) is not int or not 0<=value<=180:
                raise ValueError("Invalid storm intensity")
            seen.add(k)
        if self.cells and (self.centre,self.intensity) not in self.cells:
            raise ValueError("Focused cell differs from the storm")
        if type(self.origins) is not tuple or len(self.origins)>N:
            raise ValueError("Invalid rainfall origins")
        located=set()
        for k,x,z in self.origins:
            if (any(type(i) is not int for i in (k,x,z)) or k not in seen or k in located
                    or abs(x)>140 or abs(z)>96
                    or int(np.argmin(np.sum((XZ[:N]-(x,z))**2,axis=1)))!=k):
                raise ValueError("A rain origin must lie in its selected catchment")
            located.add(k)

    @property
    def peak(self):
        return max((v for _,v in self.cells),default=self.intensity)

    def weights(self):
        if self.centre==CLEAR or self.peak==0:
            return np.ones(N)
        origins={k:(x,z) for k,x,z in self.origins}
        def profile(k):
            d2=np.sum(np.square(XZ[:N]-origins.get(k,XZ[k])),axis=1)
            return .12 + .88*np.exp(-d2/(2*65**2))
        if len(self.cells)<2:
            return profile(self.centre)
        # Overlap uses the stronger cell. No double-counting water and
        # no inlet receives more than the highest user-specified intensity.
        return np.maximum.reduce([profile(k)*v for k,v in self.cells])/self.peak


def rain_line(profile: int | Pulse | RainEstimate, seconds: int = FINAL) -> np.ndarray:
    if isinstance(profile, (Pulse,RainEstimate)) and seconds >= 0:
        out = np.zeros(seconds + 1)
        out[1:481] = profile.peak
        return out
    if not isinstance(profile, (int, np.integer)) or not 0 <= profile < len(RAIN) or seconds < 0:
        raise ValueError("Invalid rain profile")
    out = np.zeros(seconds + 1)
    for start, strength in RAIN[profile]:
        out[start + 1:] = strength
    return out


def code(site: int) -> str:
    return "OK" if site == CLEAR else f"D{site+1:02d}"


@dataclass(frozen=True, slots=True)
class Case:
    site: int
    loss: float  # percent of local conduit conveyance
    additional: tuple[tuple[int, float], ...] = ()
    def __post_init__(self):
        if not (0 <= self.site < N and 0 < self.loss <= 100 or self.site == CLEAR and self.loss == 0):
            raise ValueError("Invalid candidate")
        seen = {self.site}
        for i,v in self.additional:
            if self.site==CLEAR or i in seen or not 0 <= i < N or not 0 < v <= 100:
                raise ValueError("Invalid additional blockage")
            seen.add(i)

    @property
    def points(self):
        return () if self.site == CLEAR else ((self.site,self.loss), *self.additional)

    @classmethod
    def from_points(cls, points):
        items = tuple(sorted(points))
        return cls(items[0][0], items[0][1], items[1:]) if items else cls(CLEAR, 0)


CASES = (Case(CLEAR, 0), *(Case(i, loss) for i in range(N) for loss in SEVERITIES))
D = np.asarray(SPEC["diameters"])
SHAFT = SPEC["shaftArea"]
A = np.asarray(SPEC["catchments"]) * SPEC["coefficients"] / 3_600_000
DEST = np.array(SPEC["to"])
XZ = np.array([(x, z) for z in SPEC["z"] for x in SPEC["x"]] + [tuple(SPEC["outfall"][:2])], dtype=float)
Z = np.array([SPEC["depthBase"] + (i // 4) * SPEC["depthStep"] + SPEC["offsets"][i % 4] for i in range(N)]
             + [SPEC["outfall"][2]])
LENGTH = np.linalg.norm(XZ[DEST] - XZ[:N], axis=1)
SLOPE = (Z[DEST] - Z[:N]) / LENGTH
RATIOS = np.arange(101)[:, None] / 100.
THETA = 2 * np.arccos(1 - 2 * RATIOS)
AREA = D**2 * (THETA - np.sin(THETA)) / 8
WET = THETA * D / 2
RAD = np.divide(AREA, WET, out=np.zeros_like(AREA), where=WET > 0)
RATING = AREA * RAD**(2/3) * np.sqrt(SLOPE) / SPEC["roughness"]
FULL = RATING[-1].copy()
np.minimum(RATING, FULL, out=RATING)
STORES = AREA * LENGTH + SHAFT * RATIOS * D
MAXIMUM = STORES[-1] + SHAFT * (Z[:N] - D)
ROUTE = np.eye(N + 1)[DEST, :N]
if (SLOPE <= 0).any() or np.any(np.diff(STORES, axis=0) <= 0):
    raise ValueError("Invalid drainage geometry")

# Offset per-column tables so one interpolation evaluates all twelve sections.
STRIDE = 1 + math.ceil(float(MAXIMUM.max()))
OFF = np.arange(N) * STRIDE
# Close each table with a vertical shaft segment. The extra point is
# essential: a surcharged shaft must never interpolate toward the next pipe.
VOL = (np.vstack([STORES, MAXIMUM]) + OFF).T.ravel()
RATE = np.vstack([RATING, FULL]).T.ravel()
H = np.vstack([RATIOS * D, Z[:N]]).T.ravel()


def head(stored):
    return np.interp(stored + OFF, VOL, H)


def factors(cases):
    factor = np.ones((len(cases), N))
    for i, case in enumerate(cases):
        if case.site != CLEAR:
            factor[i, case.site] -= case.loss / 100.
            for j,value in case.additional:
                factor[i, j] -= value / 100.
    return factor


@dataclass(slots=True)
class Pipes:
    elapsed: int
    rain: np.ndarray         # seconds from this checkpoint, inclusive
    volume: np.ndarray       # [time, candidate, manhole] in m³
    flow: np.ndarray         # transfer during the previous second in m³/s
    spill: np.ndarray        # local spill in m³ during the previous second
    capacity: np.ndarray     # [candidate, manhole] pre-intervention, m³/s
    after: np.ndarray        # post-intervention
    delay: int
    catchment: np.ndarray   # local rain scaling times runoff area

    def depths(self, at):
        return head(self.volume[at])

    def budget_error(self):
        inp = (self.rain[1:] * self.catchment.sum()).cumsum()[:, None]
        out = (self.flow[1:, :, 10] + self.spill[1:].sum(-1)).cumsum(axis=0)
        change = self.volume[1:].sum(-1) - self.volume[0].sum(-1)
        err = np.abs(inp - out - change)
        return float(np.max(err, initial=0)), float(np.max(err / np.maximum(inp, 1.), initial=0))


def route(cases, rain, *, elapsed=0, checkpoint=None, clear=CLEAR, delay=0, additional=(), catchment=None, restore=1.):
    """Run a bank of counterfactuals. A repair does not erase past spill.

    A dispatch completed at delay s takes effect on interval (delay,delay+1].
    Routing uses the preceding step's storage for all nodes together.
    """
    if not cases or not 0 <= clear <= CLEAR or delay < 0:
        raise ValueError("Invalid action")
    rain = np.asarray(rain, dtype=float)
    if rain.ndim != 1 or len(rain) == 0 or not np.isfinite(rain).all() or rain.min() < 0 or rain.max() > 180:
        raise ValueError("Invalid rain boundary")
    vol = np.empty((len(rain), len(cases), N))
    flow = np.empty_like(vol)
    spill = np.empty_like(vol)
    if checkpoint is None:
        vol[0] = 0
        flow[0] = 0
        spill[0] = 0
    else:
        vol[0], flow[0], spill[0] = checkpoint
    factor = factors(cases)
    repaired = factor.copy()
    if not 0<=restore<=1:
        raise ValueError('Invalid restored capacity')
    if clear != CLEAR:
        repaired[:, clear] = np.minimum(1.,factor[:,clear]+restore)
    if additional:
        if clear==CLEAR or any(not 0<=i<N or i==clear for i in additional):
            raise ValueError("Invalid clearance set")
        repaired[:,list(additional)] = np.minimum(1.,factor[:,list(additional)]+restore)
    area = A if catchment is None else np.asarray(catchment,float)
    if area.shape!=(N,) or not np.isfinite(area).all() or (area<0).any():
        raise ValueError("Invalid catchment vector")
    incoming = rain[:, None] * area
    for k in range(1, len(rain)):
        last = vol[k-1]
        q = np.interp(last + OFF, VOL, RATE) * (repaired if k > delay else factor)
        np.minimum(q, last, out=q)
        flow[k] = q
        after = last - q + incoming[k] + q @ ROUTE
        np.maximum(after - MAXIMUM, 0., out=spill[k])
        np.minimum(after, MAXIMUM, out=vol[k])
    return Pipes(elapsed, rain, vol, flow, spill, factor * FULL, repaired * FULL, delay, area)
