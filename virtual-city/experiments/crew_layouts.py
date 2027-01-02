"""Offline test of crew reopening order on alternative gravity layouts."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
from itertools import product, repeat
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [str(HERE), str(HERE.parent / "app")]

import crew_order as crew
from crew_order import timing
from harbour.flood import hydro as h
from harbour.flood.forecast import EVENT_M3, SAMPLE, joint_error
from harbour.flood.terrain import DT, streets

SNAPSHOT = HERE / "crew-layouts.json"
TERMINAL = 10  # D11 remains the only export, as in the model's water ledger.
WIDTHS = (870, 650)  # Original bore and the narrower size used at D10, in mm.


def choices(i):
    """Allow one street block downhill, keeping the recorded link first."""
    if i == TERMINAL:
        return (h.N,)
    cols = len(h.SPEC["x"])
    row, col = divmod(i, cols)
    original = int(h.DEST[i])
    neighbours = [j for j in range(h.N) if h.Z[j] > h.Z[i]
                  and abs(j // cols - row) + abs(j % cols - col) == 1]
    neighbours.remove(original)
    return (original, *neighbours)


OPTIONS = tuple(map(choices, range(h.N)))


@dataclass(frozen=True)
class Geometry:
    routes: np.ndarray
    maximum: np.ndarray
    offset: np.ndarray
    volume: np.ndarray
    rate: np.ndarray
    full: np.ndarray


def geometry(links, width):
    if (len(links) != h.N or any(j not in OPTIONS[i] for i, j in enumerate(links))
            or width not in WIDTHS):
        raise ValueError("Unexpected layout")
    dest = np.array(links, dtype=int)
    # Only upstream branches vary. Reuse the original two-step crew rule.
    if tuple(i for i, j in enumerate(links) if j in (TERMINAL, h.N)) != crew.OUTLET:
        raise ValueError("Changed eligible outlet crews")
    length = np.linalg.norm(h.XZ[dest] - h.XZ[:h.N], axis=1)
    slope = (h.Z[dest] - h.Z[:h.N]) / length
    if not np.all(slope > 0):
        raise ValueError("Non-descending link")

    # Rebuild the same circular-section tables as hydro.py for each layout.
    # Leave the running city, its rating curves and its routing matrix alone.
    d = h.D.copy()
    d[TERMINAL] = width / 1000
    area = d**2 * (h.THETA - np.sin(h.THETA)) / 8
    wet = h.THETA * d / 2
    radius = np.divide(area, wet, out=np.zeros_like(area), where=wet > 0)
    rating = area * radius**(2/3) * np.sqrt(slope) / h.SPEC["roughness"]
    full = rating[-1].copy()
    np.minimum(rating, full, out=rating)
    stores = area * length + h.SHAFT * h.RATIOS * d
    maximum = stores[-1] + h.SHAFT * (h.Z[:h.N] - d)
    offset = np.arange(h.N) * (1 + int(np.ceil(maximum.max())))
    volume = (np.vstack([stores, maximum]) + offset).T.ravel()
    rate = np.vstack([rating, full]).T.ravel()
    if not np.all(np.diff(volume) > 0):
        raise ValueError("Invalid storage table")
    return Geometry(np.eye(h.N + 1)[dest, :h.N], maximum, offset, volume, rate, full)


@dataclass(frozen=True)
class Storm:
    at: int
    rain: np.ndarray
    catchment: np.ndarray
    before: np.ndarray
    after: np.ndarray
    release: np.ndarray


def storm(pair):
    early, full = pair
    at = h.START + timing.SECONDS * int(early["visits"])
    inspection = timing.SECONDS * (int(full["visits"]) - int(early["visits"]))
    targets = tuple(map(int, full["targets"].split()))
    schedules = crew.schedules(targets, inspection)
    method = crew.Method("jet", targets[0], targets[1:])
    release = np.full((len(crew.PLANS), h.N), at + h.HORIZON + 1)
    for k, key in enumerate(crew.PLANS):
        for i, t in schedules[key].items():
            release[k, i] = at + t
    # Take only exogenous inputs from this plant. Reusing its stored water
    # would apply the original layout to the first part of every storm.
    plant = timing.plant_for(early)
    before = h.factors(plant.cases)[0]
    after = before.copy()
    after[list(targets)] = np.minimum(1., before[list(targets)] + method.restore)
    if not np.allclose(after, 1.) or at % DT:
        raise ValueError("Unexpected jet plan or timing")
    return Storm(at, plant.boundary[:at + h.HORIZON + 1], plant.pipes.catchment,
                 before, after, release)


def replay(g, s):
    """Run all schedules side by side from a dry city. No flow changes at t itself."""
    storage = np.zeros((len(s.rain), *s.release.shape))
    flow = np.zeros_like(storage)
    spill = np.zeros_like(storage)
    incoming = s.rain[:, None] * s.catchment
    for k in range(1, len(s.rain)):
        last = storage[k - 1]
        factors = np.where(k > s.release, s.after, s.before)
        q = np.interp(last + g.offset, g.volume, g.rate) * factors
        np.minimum(last, q, out=flow[k])
        # Preserve route()'s one-row reduction order for each paired plan.
        transfer = (flow[k, :, None, :] @ g.routes)[:, 0, :]
        level = last - flow[k] + incoming[k] + transfer
        np.maximum(level - g.maximum, 0., out=spill[k])
        np.minimum(level, g.maximum, out=storage[k])
    pipes = h.Pipes(0, s.rain, storage, flow, spill,
                    np.broadcast_to(s.before * g.full, s.release.shape),
                    np.broadcast_to(s.after * g.full, s.release.shape),
                    int(s.release.min()), s.catchment)
    surface = streets(pipes, sample=SAMPLE)
    errors = [pipes.budget_error()[1], surface.relative, joint_error(pipes, surface)[1]]
    if not all(np.isfinite(v) and v < 1e-8 for v in errors):
        raise ValueError("Water balance failed")
    return pipes, surface


def compare(volumes, peaks):
    """Use simultaneous release in this layout as the paired control."""
    total = volumes.sum(axis=2)
    results = {}
    for k, key in enumerate(crew.PLANS):
        row = dict(meanSpillM3=round(float(total[:, k].mean()), 6),
                   meanPeakCm=round(float(peaks[:, k].mean()), 6))
        if key != "together":
            local = volumes[:, k] - volumes[:, 0]
            higher = (local >= EVENT_M3).any(axis=1)
            delta = total[:, k] - total[:, 0]
            tol = crew.spill_map.TOTAL_TOLERANCE
            row.update(byInlet=(local >= EVENT_M3).sum(axis=0).tolist(),
                       higherInlets=int(higher.sum()), higherTotals=int((delta > tol).sum()),
                       higherPeaks=int((peaks[:, k] - peaks[:, 0] > crew.PEAK_TOLERANCE).sum()),
                       lowerTotalWithRise=int(((delta < -tol) & higher).sum()),
                       worstRiseM3=round(float(local.max(initial=0)), 6))
        results[key] = row
    return results


def evaluate(spec, storms):
    links, width = spec
    g = geometry(links, width)
    volumes, peaks = [], []
    for s in storms:
        pipes, surface = replay(g, s)
        # Exclude the decision instant's spill, include the existing street depth.
        volumes.append(pipes.spill[s.at + 1:].sum(axis=0))
        peaks.append(surface.series[s.at // DT:].max(axis=0) * 100)
    return dict(to=list(links), outletMm=width, **compare(np.array(volumes), np.array(peaks)))


def experiment():
    raw = timing.SOURCE.read_bytes()
    ref = json.loads(crew.SNAPSHOT.read_bytes())
    storms = [storm(pair) for pair in timing.pairs(raw)]
    if sha256(raw).hexdigest() != ref["sourceSha256"] or len(storms) != ref["cases"]:
        raise ValueError("Unexpected service sample")
    specs = product(product(*OPTIONS), WIDTHS)
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(evaluate, specs, repeat(storms)))
    recorded = ref["settings"][0]["delays"][0]
    for plan in crew.PLANS:
        if any(recorded[plan][key] != value for key, value in rows[0][plan].items()
               if key in recorded[plan]):
            raise ValueError("Changed original crew comparison")
    return dict(synthetic=True, sourceSha256=ref["sourceSha256"], cases=len(storms),
                thresholdM3=EVENT_M3, options=list(map(list, OPTIONS)), layouts=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print the aggregate")
    args = parser.parse_args()
    data = experiment()
    if args.json:
        print(json.dumps(data, allow_nan=False))
    elif data != json.loads(SNAPSHOT.read_bytes()):
        raise SystemExit("Layout results differ from the preview")
    else:
        print(f"PASS {len(data['layouts'])} configurations, {data['cases']} storms, "
              f"{len(crew.PLANS)} schedules, original control and water balances")


if __name__ == "__main__":
    main()
