"""Offline test of crew reopening order on alternative gravity layouts."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from hashlib import sha256
from itertools import product, repeat
import json
from math import gcd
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
OTHER_JETS = HERE / "crew-other-jets.json"
TERMINAL = 10  # D11 remains the only export, as in the model's water ledger.
WIDTHS = (870, 650)  # Original bore and the narrower size used at D10, in mm.
RECOVERY = (100, 75, 50, 25, 0)  # Percent of the lost D11 rating restored.
PLANS = (*crew.PLANS, "capacity")
MAX_RAIN = 180  # Upper endpoint of the public Pulse input range, mm/h.


def model_identity():
    """Pin the installed source and the evaluated rating tables used in this run."""
    directory = Path(h.__file__).parent
    sources = {name: sha256((directory / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
               for name in ("hydro.py", "terrain.py", "network.json")}
    tables = {name: sha256(np.asarray(getattr(h, name), dtype="<f8").tobytes()).hexdigest()
              for name in ("A", "FULL", "MAXIMUM", "VOL", "RATE", "ROUTE")}
    return dict(sourceSha256=sources, tableSha256=tables)


def check_inputs():
    """Check the two published aggregates without replaying the storms."""
    source = sha256(timing.SOURCE.read_bytes()).hexdigest()
    identity = model_identity()
    for path in (SNAPSHOT, OTHER_JETS):
        data = json.loads(path.read_bytes())
        if source != data["sourceSha256"] or data.get("model") != identity:
            raise ValueError(f"Stale service or hydraulic inputs in {path.name}")
        if data["maxRainMmH"] != MAX_RAIN:
            raise ValueError(f"Stale design bound in {path.name}")
    h.Pulse(MAX_RAIN)
    try:
        h.Pulse(MAX_RAIN + 1)
    except ValueError:
        return
    raise ValueError("Public rain range exceeds the design bound")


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
    d = h.D.copy()
    d[TERMINAL] = width / 1000
    return hydraulic_tables(dest, length, slope, d)


def hydraulic_tables(dest, length, slope, d):
    """Build circular-section tables for a dry replay. Every export routes outside."""
    if not np.all(slope > 0):
        raise ValueError("Non-descending link")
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


def inflow_bound(g):
    """All immediate feeders at their ratings plus maximum local runoff, m³/s."""
    return g.full @ g.routes + MAX_RAIN * h.A


def capacity_schedule(g, ready):
    """Use only public design data and scheduled readiness of recorded targets."""
    finish = max(ready.values())
    bound = inflow_bound(g)
    # Process from the outfall back up the strictly downhill graph. Each pipe
    # passes upstream the time at which a feeder may reopen. Even an untargeted
    # pipe can restrict the route. A bottleneck can itself drain early.
    allow = np.zeros(h.N, dtype=int)
    result = {}
    for node in np.argsort(-h.Z[:h.N]):
        i = int(node)
        downstream = np.flatnonzero(g.routes[i])
        earliest = int(allow[downstream[0]]) if len(downstream) else 0
        if i in ready:
            earliest = max(earliest, ready[i])
            result[i] = earliest
        allow[i] = earliest if g.full[i] >= bound[i] else finish
    return result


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


def with_capacity(g, s):
    """Append the geometry-dependent schedule without altering the controls."""
    times = s.release[crew.PLANS.index("ready")]
    targets = {i: int(t) for i, t in enumerate(times) if t < len(s.rain)}
    plan = capacity_schedule(g, targets)
    release = times.copy()
    for i, t in plan.items():
        release[i] = t
    if (plan.keys() != targets.keys() or max(plan.values()) != max(targets.values())
            or np.any(release < times) or np.any(release > s.release[0])):
        raise ValueError("Changed targets, crew readiness or final completion")
    return replace(s, release=np.vstack([s.release, release]))


def vary_recovery(s):
    """Repeat the already scheduled jobs, changing only the effect of D11's repair."""
    release = np.tile(s.release, (len(RECOVERY), 1))
    after = np.broadcast_to(s.after, release.shape).copy()
    lost = s.after[TERMINAL] - s.before[TERMINAL]
    # The full-repair block stays bit-for-bit identical to the original replay.
    for level, percent in enumerate(RECOVERY[1:], 1):
        rows = slice(level * len(s.release), (level + 1) * len(s.release))
        after[rows, TERMINAL] = s.before[TERMINAL] + lost * (percent / 100)
    return replace(s, release=release, after=after)


def route_arrays(g, s):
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
    return storage, flow, spill


def replay(g, s):
    """Score the single D11 outlet with the installed water ledgers."""
    storage, flow, spill = route_arrays(g, s)
    pipes = h.Pipes(0, s.rain, storage, flow, spill,
                    np.broadcast_to(s.before * g.full, s.release.shape),
                    np.broadcast_to(s.after * g.full, s.release.shape),
                    int(s.release.min()), s.catchment)
    # The other jet decisions occur at different offsets on the street grid.
    surface = streets(pipes, sample=gcd(SAMPLE, len(s.rain) - 1))
    errors = [pipes.budget_error()[1], surface.relative, joint_error(pipes, surface)[1]]
    if not all(np.isfinite(v) and v < 1e-8 for v in errors):
        raise ValueError("Water balance failed")
    return pipes, surface


def compare(volumes, peaks):
    """Use simultaneous release in this layout as the paired control."""
    total = volumes.sum(axis=2)
    results = {}
    for k, key in enumerate(PLANS):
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


def evaluate(spec, storms, recorded_peaks=None, *, sweep=False):
    links, width = spec
    g = geometry(links, width)
    volumes, peaks = [], []
    early = np.zeros(h.N, dtype=int)
    for base in storms:
        s = with_capacity(g, base)
        early += s.release[-1] < s.release[0]
        unchanged = s.before[TERMINAL] == s.after[TERMINAL]
        if sweep and not unchanged:
            s = vary_recovery(s)
        pipes, surface = replay(g, s)
        # Exclude the decision instant's spill, include the existing street depth.
        spill = pipes.spill[s.at + 1:].sum(axis=0)
        peak = surface.series[s.at // DT:].max(axis=0) * 100
        if sweep and unchanged:
            # A clear outlet has no lost capacity to recover at any level.
            spill = np.tile(spill, (len(RECOVERY), 1))
            peak = np.tile(peak, len(RECOVERY))
        volumes.append(spill)
        peaks.append(peak)
    if recorded_peaks is not None and not np.allclose(
            np.array(peaks)[:, 0], recorded_peaks, rtol=0, atol=crew.PEAK_TOLERANCE):
        raise ValueError("Mismatch with recorded service peaks")
    # Each recovery level has its own simultaneous control. Always compare
    # crews with the same final capacity on the same storm.
    volumes = np.array(volumes)
    peaks = np.array(peaks)
    results = compare(volumes[:, :len(PLANS)], peaks[:, :len(PLANS)])
    if sweep:
        results["partial"] = []
        for level, percent in enumerate(RECOVERY[1:], 1):
            block = slice(level * len(PLANS), (level + 1) * len(PLANS))
            results["partial"].append(dict(recoveredPct=percent,
                                           **compare(volumes[:, block], peaks[:, block])))
    results["capacity"].update(earlyByInlet=early.tolist(),
                               outletCapacityM3s=round(float(g.full[TERMINAL]), 6),
                               outletBoundM3s=round(float(inflow_bound(g)[TERMINAL]), 6))
    return dict(to=list(links), outletMm=width, **results)


def layout_sweep(spec, storms, recorded_peaks=None):
    return evaluate(spec, storms, recorded_peaks, sweep=True)


def experiment():
    raw = timing.SOURCE.read_bytes()
    ref = json.loads(crew.SNAPSHOT.read_bytes())
    storms = [storm(pair) for pair in timing.pairs(raw)]
    if sha256(raw).hexdigest() != ref["sourceSha256"] or len(storms) != ref["cases"]:
        raise ValueError("Unexpected service sample")
    specs = product(product(*OPTIONS), WIDTHS)
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(layout_sweep, specs, repeat(storms)))
    recorded = ref["settings"][0]["delays"][0]
    for plan in crew.PLANS:
        if any(recorded[plan][key] != value for key, value in rows[0][plan].items()
               if key in recorded[plan]):
            raise ValueError("Changed original crew comparison")
    return dict(synthetic=True, sourceSha256=ref["sourceSha256"], model=model_identity(),
                cases=len(storms), maxRainMmH=MAX_RAIN,
                thresholdM3=EVENT_M3, options=list(map(list, OPTIONS)), layouts=rows)


def other_jets():
    """Use the remaining jet decisions at their own dispatch times on the original links."""
    raw = timing.SOURCE.read_bytes()
    if sha256(raw).hexdigest() != json.loads(crew.SNAPSHOT.read_bytes())["sourceSha256"]:
        raise ValueError("Unexpected service sample")
    rows = list(crew.other_jets(raw))
    # Inspections are already complete at dispatch, so no extra visits remain.
    storms = [storm((row, row)) for row in rows]
    recorded = [float(row["afterCm"]) for row in rows]
    specs = [(h.DEST.tolist(), width) for width in WIDTHS]
    with ProcessPoolExecutor(max_workers=len(specs)) as pool:
        results = list(pool.map(layout_sweep, specs, repeat(storms), [recorded, None]))
    targeted = sum(s.release[0, TERMINAL] < len(s.rain) for s in storms)
    return dict(cases=len(storms), layouts=results, targeted=int(targeted),
                sourceSha256=sha256(raw).hexdigest(), model=model_identity(), maxRainMmH=MAX_RAIN)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print the aggregate instead of checking the snapshot")
    parser.add_argument("--other-jets", action="store_true", help="Check remaining jet plans at both diameters")
    parser.add_argument("--check-inputs", action="store_true", help="Verify source and model identity only")
    args = parser.parse_args()
    if args.check_inputs:
        if args.json or args.other_jets:
            parser.error("--check-inputs checks both snapshots without running a replay")
        check_inputs()
        print("PASS both samples, hydraulic and terrain sources, network, rating tables and Pulse limit")
        return
    data = other_jets() if args.other_jets else experiment()
    expected = OTHER_JETS if args.other_jets else SNAPSHOT
    if args.json:
        print(json.dumps(data, allow_nan=False))
    elif data != json.loads(expected.read_bytes()):
        raise SystemExit(f"Layout results differ from {expected.name}")
    else:
        print(f"PASS {expected.name}, {len(data['layouts'])} configurations, {len(RECOVERY)} repair levels, "
              f"{data['cases']} storms, {len(PLANS)} schedules, original control and water balances")


if __name__ == "__main__":
    main()
