"""Two independent outfalls on the Virtual City street grid, offline only."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [str(HERE), str(HERE.parent / "app")]

import crew_layouts as lab
from harbour.flood import hydro as h
from harbour.flood.terrain import CELL, DT, streets

SNAPSHOT = HERE / "crew-outfalls.json"
OUTLETS = (9, 10)  # D10 goes directly south to a new exit. D11 keeps its outfall.
LINKS = h.DEST.copy()
LINKS[list(OUTLETS)] = h.N
DIAMETERS = h.D.copy()
DIAMETERS[[8, 11]] = .60  # D09 and D12 now admit early upstream releases.
PLANS = ("together", "capacity", "basin", "path")
STRESS_LOSS = 60


def geometry():
    """Use the original outfall depth and shore coordinate for both exports."""
    ends = h.XZ[LINKS].copy()
    ends[list(OUTLETS), 0] = h.XZ[list(OUTLETS), 0]
    length = np.linalg.norm(ends - h.XZ[:h.N], axis=1)
    slope = (h.Z[LINKS] - h.Z[:h.N]) / length
    return lab.hydraulic_tables(LINKS, length, slope, DIAMETERS)


def downstream(site):
    """Return the pipes below this site, terminating at its own outfall."""
    path = []
    while LINKS[site] != h.N:
        site = int(LINKS[site])
        path.append(site)
    return path


def releases(g, storm):
    # Only topology, public design ratings, requested jobs and times enter here.
    scheduled = lab.with_capacity(g, storm)
    group, capacity = scheduled.release[[0, -1]]
    targeted = group < len(storm.rain)
    basin, path = capacity.copy(), capacity.copy()
    for i in np.flatnonzero(targeted):
        route = downstream(i)
        if route and targeted[route[-1]]:
            basin[i] = group[i]
        if any(targeted[j] for j in route):
            path[i] = group[i]
    return np.stack([group, capacity, basin, path])


def stress(storm):
    """Repeat the same jobs and dispatch clock under uniform, heavier load."""
    pulse = h.Pulse(lab.MAX_RAIN)
    targeted = storm.release[0] < len(storm.rain)
    before = np.where(targeted, 1 - STRESS_LOSS / 100, 1.)
    if STRESS_LOSS / 100 > lab.crew.Method("jet", 0).restore:
        raise ValueError("A successful jet must clear the synthetic restriction")
    return replace(storm, before=before, after=np.ones(h.N), catchment=h.A,
                   rain=h.rain_line(pulse, len(storm.rain) - 1))


@dataclass
class History:
    """Street inputs for two outlets. The live Pipes ledger counts D11 only."""
    rain: np.ndarray
    volume: np.ndarray
    flow: np.ndarray
    spill: np.ndarray


def check_balance(pipes, surface, catchment):
    """Test each basin every second, the streets every step and the joint final balance."""
    exports = np.zeros(pipes.volume.shape[1])
    for end in OUTLETS:
        sites = [i for i in range(h.N) if i == end or end in downstream(i)]
        rain = np.cumsum(pipes.rain[1:] * catchment[sites].sum())[:, None]
        out = pipes.flow[1:, :, end] + pipes.spill[1:, :, sites].sum(axis=2)
        storage = pipes.volume[1:, :, sites].sum(axis=2)
        residual = rain - np.cumsum(out, axis=0) - storage
        if not np.all(np.abs(residual) < 1e-8 * np.maximum(1., rain)):
            raise ValueError(f"Water balance failed for D{end+1:02d}")
        exports += pipes.flow[1:, :, end].sum(axis=0)
    received = pipes.rain[1:].sum() * catchment.sum()
    retained = pipes.volume[-1].sum(axis=1) + surface.depth[-1].sum(axis=1) * CELL
    total = retained + exports + surface.shore[-1] + surface.seep[-1] + surface.pumped[-1]
    if not surface.relative < 1e-8 or not np.all(np.abs(total - received) < 1e-8 * max(1., received)):
        raise ValueError("Street or joint water balance failed")


def simulate(g, storm):
    pipes = History(storm.rain, *lab.route_arrays(g, storm))
    # Only the last depth map is needed. series still includes every street step.
    surface = streets(pipes, sample=len(storm.rain) - 1)
    check_balance(pipes, surface, storm.catchment)
    return pipes, surface


def trials(g, storm):
    """Pair each single failed job with Together under that exact same failure."""
    plans = releases(g, storm)
    jobs = np.flatnonzero(plans[0] < len(storm.rain))
    if not np.array_equal(jobs, np.flatnonzero(storm.before < 1)) or not np.all(storm.after == 1):
        raise ValueError("Expected a complete repair plan with one job per clog")
    # Simulate identical schedules once, then expand back to the full paired sample.
    unique, inverse = np.unique(plans, axis=0, return_inverse=True)
    outcome = np.tile(storm.after, (len(jobs) + 1, 1))
    outcome[np.arange(1, len(outcome)), jobs] = storm.before[jobs]
    batch = replace(storm, release=np.tile(unique, (len(outcome), 1)),
                    after=np.repeat(outcome, len(unique), axis=0))
    pipes, street = simulate(g, batch)
    spill = pipes.spill[storm.at + 1:].sum(axis=0)
    peak = street.series[storm.at // DT:].max(axis=0) * 100
    ix = np.arange(len(outcome))[:, None] * len(unique) + inverse.reshape(1, -1)
    return jobs, np.any(plans != plans[0], axis=1), spill[ix], peak[ix]


def run_case(row):
    g = geometry()
    original = lab.storm((row, row))
    return trials(g, original), trials(g, stress(original))


def summarize(cases):
    """Weight each job once in the failure rows and report distinct plans too."""
    failed = np.concatenate([np.r_[-1, jobs] for jobs, *_ in cases])
    case = np.repeat(np.arange(len(cases)), [1 + len(jobs) for jobs, *_ in cases])
    changes = np.stack([record[1] for record in cases])
    spill = np.concatenate([record[2] for record in cases])
    peak = np.concatenate([record[3] for record in cases])
    total = spill.sum(axis=2)
    result = {}
    outlet = np.isin(failed, OUTLETS)
    for label, mask in (("success", failed == -1), ("failedOutlet", outlet),
                        ("failedUpstream", (failed != -1) & ~outlet)):
        if not mask.any():
            continue
        ids = np.unique(case[mask])
        row = dict(trials=int(mask.sum()), plans=len(ids))
        for k, plan in enumerate(PLANS):
            delta = total[mask, k] - total[mask, 0]
            depth = peak[mask, k] - peak[mask, 0]
            local = (spill[mask, k] - spill[mask, 0]).max(axis=1)
            higher = delta > lab.crew.spill_map.TOTAL_TOLERANCE
            deeper = depth > lab.crew.PEAK_TOLERANCE
            rise = local >= lab.EVENT_M3
            row[plan] = dict(changedPlans=int(changes[ids, k].sum()),
                             meanSpillM3=round(float(total[mask, k].mean()), 6),
                             meanPeakCm=round(float(peak[mask, k].mean()), 6),
                             higherTotals=int(higher.sum()), higherPeaks=int(deeper.sum()),
                             higherInlets=int(rise.sum()), worstLocalM3=round(float(local.max(initial=0)), 6),
                             plansWithRise=len(np.unique(case[mask][higher | deeper | rise])))
        result[label] = row
    return result


def inputs():
    lab.check_inputs()
    ref = json.loads(lab.OTHER_JETS.read_bytes())
    g = geometry()
    tables = {k: sha256(np.asarray(v, dtype="<f8").tobytes()).hexdigest()
              for k, v in vars(g).items()}
    return dict(serviceSha256=ref["sourceSha256"], model=ref["model"],
                geometrySha256=tables,
                destinations=LINKS.tolist(), diametersM=DIAMETERS.tolist(),
                maxRainMmH=lab.MAX_RAIN, stressLossPct=STRESS_LOSS)


def experiment():
    identity = inputs()
    rows = list(lab.crew.other_jets(lab.timing.SOURCE.read_bytes()))
    with ProcessPoolExecutor(max_workers=2) as pool:
        recorded, stressed = zip(*pool.map(run_case, rows))
    return dict(inputs=identity, recorded=summarize(recorded), stress=summarize(stressed))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--json", action="store_true", help="Print public aggregate results")
    mode.add_argument("--check-inputs", action="store_true", help="Verify inputs without a replay")
    args = parser.parse_args()
    if args.check_inputs:
        if inputs() != json.loads(SNAPSHOT.read_bytes())["inputs"]:
            raise SystemExit("Two-outfall inputs changed")
        print("PASS source data, hydraulic model, layout and stress settings")
        return
    actual = experiment()
    if args.json:
        print(json.dumps(actual, indent=2, allow_nan=False))
    elif json.loads(SNAPSHOT.read_bytes()) != actual:
        raise SystemExit("Two-outfall results differ from the snapshot")
    else:
        counts = actual["recorded"]
        failures = counts["failedOutlet"]["trials"] + counts["failedUpstream"]["trials"]
        print(f"PASS {counts['success']['plans']} plans, {failures} single failures per cohort, "
              "recorded and stress, both basin and street balances")


if __name__ == "__main__":
    main()
