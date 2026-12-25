"""A synthetic finite-volume road grid with equal and opposite face fluxes.

Horizontal road grades, crossfall and shallow depressions are illustrative.
Buildings and raised pavements are closed faces. The grid receives shaft spill,
not a second copy of rainfall. There is no hydraulic back-coupling to the pipes.
"""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from .hydro import CLEAR, N, SPEC, XZ, Pipes

DX = 3.5
DZ = 3.2
CELL = DX * DZ
DT = 5
NX = 84
NZ = 64
PUMP_RATE = .145                    # m³/s, a synthetic mobile unit
SEEP = .002 / 3600.                 # 2 mm/h distributed loss on wet cells
WET_MARK = .01
ROAD_MARK = .05
CLOSED_MARK = .15                   # demonstration threshold, no safety claim

# 4 cells across each carriageway. Cell (row 0, col 0) is in the north west.
XX, ZZ = np.meshgrid((np.arange(NX) - (NX-1)/2) * DX,
                     (np.arange(NZ) - (NZ-1)/2) * DZ)
across_x = np.min(np.abs(XX[:, :, None] - SPEC["x"]), axis=-1)
across_z = np.min(np.abs(ZZ[:, :, None] - SPEC["z"]), axis=-1)
ROAD = (across_x < 7) | (across_z < 6.4)
INDEX = np.flatnonzero(ROAD)
KEY = np.full(ROAD.shape, -1, int)
KEY[ROAD] = np.arange(len(INDEX))
X, Z = XX[ROAD], ZZ[ROAD]
# Grade falls to the harbour with camber, intersections and two broad low spots.
BED = (.37 - Z * .00112 + .016 * np.cos(X / 51.)
       - .012 * np.minimum(across_x[ROAD] / DX, across_z[ROAD] / DZ)
       - .111 * np.exp(-((X+32.) / 30.)**2 - ((Z-54.) / 31.)**2)
       - .080 * np.exp(-((X-81.) / 47.)**2 - ((Z+2.) / 33.)**2))
DIST = np.hypot(X[None, :] - XZ[:N, 0, None], Z[None, :] - XZ[:N, 1, None])
BED -= .054 * np.exp(-(DIST.min(axis=0) / 10.)**2)
SOURCES = np.nonzero(DIST < 3)[1].reshape(N, 4)
PUMP_CELLS = tuple(np.flatnonzero(d < 13.) for d in DIST)
BOUNDARY = np.flatnonzero((np.abs(X) > 143) | (Z > 99.))

# Streets are counted once each, including an affected intersection on both axes.
ROAD_CELLS = tuple([np.flatnonzero(np.abs(X-x) < 7) for x in SPEC["x"]]
                   + [np.flatnonzero(np.abs(Z-z) < 6.4) for z in SPEC["z"]])
NEAR = tuple(np.flatnonzero(d < 23) for d in DIST)


def faces(a, b, conductance):
    valid = (a >= 0) & (b >= 0)
    return a[valid], b[valid], conductance


FACES = (faces(KEY[:, :-1], KEY[:, 1:], .173),
         faces(KEY[:-1, :], KEY[1:, :], .190))


@dataclass(slots=True)
class Surface:
    # [frame, scenario, active cell] depth in metres. Cumulative exits are m³.
    depth: np.ndarray
    seep: np.ndarray
    shore: np.ndarray
    pumped: np.ndarray
    peak: np.ndarray
    series: np.ndarray            # [5s step, scenario] instantaneous deepest cell
    roads: np.ndarray
    closed: np.ndarray
    exposure: np.ndarray
    step: int
    residual: float
    relative: float

    def heads(self, frame):
        return self.depth[frame][:, SOURCES].mean(-1)


def streets(pipes: Pipes, *, checkpoint=None, pump=CLEAR, delay=0, sample=DT):
    """Conserve volume on the road graph. No face may drain over 23% of its donor.

    The sum of the four upper bounds is 92%. Every transfer is applied exactly
    once to its endpoints and is computed from the same pre-transfer water level.
    """
    steps = len(pipes.rain)-1
    count = pipes.volume.shape[1]
    if sample <= 0 or sample % DT or steps % sample or delay % DT or not 0 <= pump <= CLEAR:
        raise ValueError("Intervals must align with the surface step")
    water = (np.zeros((count, len(X))) if checkpoint is None else
             np.asarray(checkpoint, dtype=float).reshape(count, len(X)).copy())
    # Contiguous scenario values per face keep the stencil cache-friendly.
    water = np.ascontiguousarray(water.T)
    initial = water.sum(axis=0) * CELL
    deposits = pipes.spill[1:].reshape(-1, DT, count, N).sum(axis=1)
    nframes = steps // sample + 1
    grid = np.empty((nframes, count, len(X)))
    grid[0] = water.T
    meters = np.zeros((nframes, 3, count))
    exits = np.zeros((3, count))
    peak = water.max(0)
    series = np.empty((len(deposits) + 1, count))
    series[0] = peak
    high = water.copy()
    exposure = np.zeros(count)
    input_volume = np.zeros(count)
    worst = relative = 0.
    for k, source in enumerate(deposits, start=1):
        elapsed = k * DT
        input_volume += source.sum(axis=1)
        water[SOURCES] += source.T[:, None, :] / (4 * CELL)
        hydraulic = water + BED[:, None]
        delta = np.zeros_like(water)
        for a, b, coefficient in FACES:
            flux = (hydraulic[a] - hydraulic[b]) * coefficient
            np.clip(flux, -.23 * water[b], .23 * water[a], out=flux)
            delta[a] -= flux
            delta[b] += flux
        water += delta
        if pump != CLEAR and elapsed > delay:
            cells = PUMP_CELLS[pump]
            pool = water[cells].sum(0) * CELL
            discharged = np.minimum(PUMP_RATE * DT, pool)
            fraction = np.divide(discharged, pool, out=np.zeros_like(pool), where=pool > 0)
            water[cells] *= (1 - fraction)[None, :]
            exits[2] += discharged
        loss = np.minimum(water, DT * SEEP)
        water -= loss
        exits[0] += loss.sum(0) * CELL
        outlet = np.maximum(0., water[BOUNDARY] - .003) * .31
        water[BOUNDARY] -= outlet
        exits[1] += outlet.sum(0) * CELL
        np.maximum(high, water, out=high)
        series[k] = water.max(0)
        np.maximum(peak, series[k], out=peak)
        exposure += np.count_nonzero(water >= ROAD_MARK, axis=0) * (CELL * DT / 60.)
        difference = np.abs(initial + input_volume - exits.sum(0) - water.sum(0) * CELL)
        worst = max(worst, float(difference.max()))
        relative = max(relative, float((difference / np.maximum(1., initial + input_volume)).max()))
        if elapsed % sample == 0:
            grid[elapsed // sample] = water.T
            meters[elapsed // sample] = exits
    roads = np.stack([high[idx].max(0) for idx in ROAD_CELLS], axis=1)
    return Surface(grid, meters[:, 0], meters[:, 1], meters[:, 2], peak, series,
                   (roads >= ROAD_MARK).sum(1), (roads >= CLOSED_MARK).sum(1),
                   exposure, sample, worst, relative)
