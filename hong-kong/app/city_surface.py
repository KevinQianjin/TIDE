"""Conservative replay. Reuse distant water only across dry cuts.

The reference trajectory records every cell it wetted, including short-lived
films. Cells that ever touch along a face belong to one group. A changed input
or a pump invalidates whole groups. After replay we also check new wet faces
against the retained reference water. Any contact expands the replay or
forces a full solve. There is no administrative or distance cut-off.
"""

from dataclasses import dataclass
import numpy as np
from city_map import arrays, W, H
from city_native import lib

WARM = 180
END = WARM + 1800
PERIOD = 10


@dataclass
class Trajectory:
    table: np.ndarray
    depths: np.ndarray
    wet: list
    points: np.ndarray
    labels: np.ndarray
    maxima: np.ndarray


def run(src, spill, pumps, delay, samples, *, trace=False, render=True, progress=None, track_peaks=False):
    """The sparse and full solvers use the identical native update."""
    d = arrays("terrain")
    c = lib()
    assert d["elevation"].shape == d["flags"].shape == (H, W)
    assert spill.shape == (END // PERIOD, len(src))
    table = np.zeros((31, 11))
    depths = np.empty((31, len(samples)), "f")
    wet = []
    maxima = np.zeros((31, 3), "i")
    points = labels = np.empty(0, "i")
    handle = c.raster(W, H, d["elevation"], d["flags"])
    if not handle:
        raise MemoryError("Terrain buffer unavailable")
    try:
        for number, bucket in enumerate(spill):
            tick = (number + 1) * PERIOD
            count = c.overland(
                handle, len(src), src, bucket, len(pumps) if tick > delay else 0, pumps, 0.045
            )
            if count < 0:
                raise RuntimeError("Surface flux failed " + str(count))
            if tick < WARM or (tick - WARM) % 60:
                continue
            t = (tick - WARM) // 60
            cells = np.empty((count, 2), "u4")
            size = c.snapshot(handle, count, cells, table[t], len(samples), samples, depths[t])
            if size < 0:
                raise RuntimeError("Grid sample failed " + str(size))
            table[t, 10] = size
            if render:
                wet.append(cells[:size].copy())
            if trace or track_peaks:
                c.extremes(handle, maxima[t])
            if progress:
                progress("surface", t)
        if trace:
            n = c.footprint(handle, 0, points, labels)
            if n < 0:
                raise RuntimeError("Invalid reference footprint")
            points = np.empty(n, "i")
            labels = np.empty(n, "i")
            if n and c.footprint(handle, n, points, labels) != n:
                raise RuntimeError("Failed to trace wet-cell adjacency")
    finally:
        c.destroy(handle)
    return Trajectory(table, depths, wet, points, labels, maxima)


class Replay:
    def __init__(self, src, spill, base):
        self.src = src
        self.spill = spill
        self.base = base
        self.ng = int(base.labels.max(initial=0)) + 1
        self.reason = ""
        # Sorted sparse index. Keep memory proportional to the wet area.
        ix = base.points.argsort()
        self.points = np.r_[base.points[ix], np.iinfo("i").max].astype("i")
        self.labels = np.r_[base.labels[ix], 0].astype("i")
        self.sources = self.zones(src)
        self.peaks = self.zones(base.maxima)
        self.cut = None
        self.rest = None
        self.covered = np.zeros(self.ng, bool)
        self.mask = None
        self.log = []

    def zones(self, pos):
        idx = np.searchsorted(self.points, pos)
        return np.where(self.points[idx] == pos, self.labels[idx], 0)

    def influenced(self, spots, shifts):
        result = np.zeros(self.ng, bool)
        if len(spots):
            for step in shifts:
                result[self.zones(spots + step)] = True
        result[0] = False
        return result

    def solve(self, spill, pumps, delay, progress=None):
        src = self.src
        face = (0, 1, -1, W, -W)
        changed = (self.spill != spill).any(axis=0)
        affects = self.influenced(src[changed], face)
        if len(pumps):
            y, x = np.mgrid[-9:10, -9:10]
            delta = (y * W + x)[x * x + y * y <= 81]
            area = (pumps[:, None] + delta).ravel()
            affects[self.zones(area)] = True
            affects[0] = False

        # Retain previously selected reference clusters. The complement can
        # only shrink, so its maximum stays exact while all witnesses survive.
        affects |= self.covered
        for _ in range(5):
            subset = changed | affects[self.sources]
            if subset.sum() > len(src) * 0.30:
                self.reason = "large"
                return None
            sub = src[subset]
            new = run(
                sub,
                np.ascontiguousarray(spill[:, subset]),
                pumps,
                delay,
                src,
                trace=True,
                progress=progress,
            )
            # A dry reference cell can now be wet or led to a city-wide
            # receiver. Include the whole component of every newly reached face.
            extra = self.influenced(new.points, face) & ~affects
            if extra.any():
                affects |= extra
                continue
            if progress:
                progress("combine", 30)
            ref = self.base
            if self.mask is None or not np.array_equal(self.mask, subset):
                self.cut = None
                self.mask = subset
            if self.cut is None:
                self.cut = run(
                    sub,
                    np.ascontiguousarray(self.spill[:, subset]),
                    np.empty(0, "i"),
                    END + 1,
                    np.empty(0, "i"),
                    render=False,
                )
            # Subtract only additive fields. Keep the exact current, road and
            # all-time maxima with a witness location for every minute. When
            # a group containing a witness enters the changed set, compute the
            # new complementary maxima, without rounding the depths to pixels.
            peak_table = ref.table
            if affects[self.peaks].any():
                if self.rest is None or affects[self.witness].any():
                    dry = ~subset
                    self.rest = run(
                        src[dry],
                        np.ascontiguousarray(self.spill[:, dry]),
                        np.empty(0, "i"),
                        END + 1,
                        np.empty(0, "i"),
                        render=False,
                        progress=(lambda _, t: progress("reference", t)) if progress else None,
                        track_peaks=True,
                    )
                    self.witness = self.zones(self.rest.maxima)
                peak_table = self.rest.table
            self.covered = affects.copy()
            rows = ref.table - self.cut.table + new.table
            rows[:, [1, 8, 9]] = np.maximum(peak_table[:, [1, 8, 9]], new.table[:, [1, 8, 9]])
            # No materialised cell is ever shared. Inactive zeros on the
            # baseline grid are included so a new plume may reach a new sample.
            z = ref.depths.copy()
            z[:, affects[self.sources]] = 0
            np.maximum(z, new.depths, out=z)
            if not hasattr(self, "wet_ids"):
                self.wet_ids = [self.zones(w[:, 0]) for w in ref.wet]
            wet = [np.concatenate((a[~affects[g]], b)) for a, b, g in zip(ref.wet, new.wet, self.wet_ids)]
            self.log.append(
                dict(replaced=int(subset.sum()), newCells=len(new.points), allCells=len(ref.points))
            )
            return Trajectory(rows, z, wet, None, None, None)
        self.reason = "open"
        return None
