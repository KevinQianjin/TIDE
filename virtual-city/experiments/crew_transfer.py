"""Offline replay of a single pre-positioned jet refill on the public work orders."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from dataclasses import dataclass
import io
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [str(HERE), str(HERE.parent / "app")]

import crew_limits as limits

checks = limits.checks
lab = limits.lab
h = limits.h
LAGS = limits.LAGS
POLICIES = ("first", "uniform", *(f"lag{lag}" for lag in LAGS))
SNAPSHOT = HERE / "crew-transfer.csv"
LOADING = HERE / "crew-loading.csv"
# Change only the travel leg. Preserve the jet setup at the destination.
XY = h.XZ[:h.N]
DT = limits.study.DT
TRAVEL = np.ceil(np.linalg.norm(XY[:, None] - XY, axis=2) / 5 / DT).astype(int) * DT
SETUP = np.array(limits.DURATION) - limits.RETURN
DIRECT = TRAVEL + SETUP


def placements(gates, sites):
    """Pre-assign the kit under each forecast before seeing the actual report."""
    first = min(gates, key=lambda j: (gates[j], j))
    earliest = min(t + int(limits.RETURN[j]) for j, t in gates.items())
    # Weight each potential single alarm equally. Score each delay separately,
    # then sum those scores for a forecast giving all delays equal weight.
    gains = {}
    for j, opening in gates.items():
        gains[j] = []
        for lag in LAGS:
            at = lag + len(sites) * checks.blind.SECONDS
            via = max(at, earliest)
            gain = sum(max(0, via + limits.DURATION[i] - opening - int(DIRECT[j, i]))
                       for i in sites) if at < opening else 0
            gains[j].append(gain)
    uniform = min(gates, key=lambda j: (-sum(gains[j]), gates[j], j))
    forecasts = [min(gates, key=lambda j: (-gains[j][k], gates[j], j)) for k in range(len(LAGS))]
    return dict(zip(POLICIES, (first, uniform, *forecasts), strict=True))


def transfer(gates, hits, report, source, depot, *, lead=None):
    """Try one direct leg. Every alarm must keep or beat its depot deadline."""
    if report >= gates[source]:
        return depot, -1
    best, destination, saved = depot, -1, 0
    for i in sorted(hits):
        opening = gates[source] + int(DIRECT[source, i])
        if opening >= depot[i]:
            continue
        # The carrier can be reused only after opening the new gate and
        # returning to the depot. Other crews keep their original openings.
        free = gates.copy()
        del free[source]
        free[i] = opening
        remaining = tuple(j for j in hits if j != i)
        candidate = limits.mobilize(free, remaining, report, "reuse", lead=lead)
        candidate[i] = opening
        if any(candidate[j] > depot[j] for j in hits):
            continue
        gain = sum(depot[j] - candidate[j] for j in hits)
        if gain > saved:
            best, destination, saved = candidate, i, gain
    return best, destination


@dataclass(frozen=True)
class Order:
    jobs: tuple
    gates: dict
    sites: tuple
    carriers: dict


def prepare(g, jobs, sites):
    if (not sites or len(set(sites)) != len(sites) or set(jobs) & set(sites)
            or any(type(i) is not int or not 0 <= i < h.N for i in sites)):
        raise ValueError("Expected distinct unassigned inspection sites")
    ready = lab.crew.schedules(jobs, 0)["ready"]
    base = checks.path(g, ready)
    gates = {j: int(base[j]) for j in sorted(jobs)}
    return Order(tuple(gates), gates, tuple(sites), placements(gates, sites))


def select_carrier(g, order, loading):
    """Pack only if every original opening stands and some single alarm benefits.

    Choose before readings, assuming prompt reporting. Returning None means
    dispatch without a refill, including when the kit would save no time.
    """
    if type(loading) is not int or loading < 0 or loading % DT:
        raise ValueError("Loading time must be a nonnegative street step")
    ready = lab.crew.schedules(order.jobs, 0)["ready"]
    report = len(order.sites) * checks.blind.SECONDS
    scores = {}
    for j, opening in order.gates.items():
        if ready[j] + loading > opening:
            continue
        delayed = ready.copy()
        delayed[j] += loading
        revised = checks.path(g, delayed)
        if any(revised[i] != at for i, at in order.gates.items()):
            continue
        saved = 0
        for i in order.sites:
            depot = limits.mobilize(order.gates, (i,), report, "reuse")
            result, _ = transfer(order.gates, (i,), report, j, depot)
            saved += depot[i] - result[i]
        if saved:
            scores[j] = (-saved, opening, j)
    return min(scores, key=scores.get, default=None)


def schedules(order, hits):
    """Columns are no recheck, depot only, then one for each possible carrier."""
    if not set(hits) <= set(order.sites) or len(set(hits)) != len(hits):
        raise ValueError("Only distinct alarms on inspected sites can trigger work")
    clocks = np.full((len(LAGS), 2 + len(order.jobs), h.N), h.HORIZON + 1)
    direct = np.full((len(LAGS), len(order.jobs)), -1)
    for j, at in order.gates.items():
        clocks[:, :, j] = at
    for k, lag in enumerate(LAGS):
        report = len(order.sites) * checks.blind.SECONDS + lag
        depot = limits.mobilize(order.gates, hits, report, "reuse")
        for i, at in depot.items():
            clocks[k, 1, i] = at
        for col, source in enumerate(order.jobs):
            result, direct[k, col] = transfer(order.gates, hits, report, source, depot)
            for i, at in result.items():
                clocks[k, col + 2, i] = at
    return clocks, direct


@dataclass(frozen=True)
class Trial:
    plan: int
    missed: int
    order: Order
    flagged: tuple
    repeats: int
    clocks: np.ndarray
    direct: np.ndarray
    spill: np.ndarray
    peak: np.ndarray

    @property
    def checks(self):
        return self.order.sites


def run_case(row):
    g = limits.study.geometry()
    plan = int(row["id"])
    orders = [q for q in checks.orders_for(g, row) if q[2]]
    if not orders:
        return {}
    prepared = {missed: prepare(g, jobs, sites) for missed, jobs, sites in orders}
    source = lab.storm((row, row))
    result = {}
    for load, storm in zip(checks.miss.LOADS, checks.miss.loads(source), strict=True):
        readings = checks.measurements(g, storm.before, plan)
        cases = []
        for missed, _, _, hits, count in checks.alarm_sets(orders, readings):
            order = prepared[missed]
            cases.append((plan, missed, order, hits, count, *schedules(order, hits)))
        # Crew counts vary between orders. Batch all possible carrier
        # schedules for a storm, including crew time spent on false alarms.
        clocks = np.concatenate([v[-2] for v in cases], axis=1)
        spill, peak = limits.replay(g, storm, clocks)
        offset = 0
        result[load] = []
        for case in cases:
            end = offset + case[-2].shape[1]
            result[load].append(Trial(*case, spill[:, offset:end], peak[:, offset:end]))
            offset = end
    return result


def experiment():
    if checks.inputs() != json.loads(checks.SNAPSHOT.read_bytes())["inputs"]:
        raise ValueError("Recheck inputs changed")
    rows = list(lab.crew.other_jets(lab.timing.SOURCE.read_bytes()))
    runs = {load: [] for load in checks.miss.LOADS}
    with ProcessPoolExecutor(max_workers=2) as pool:
        for n, case in enumerate(pool.map(run_case, rows), 1):
            for load, trials in case.items():
                runs[load].extend(trials)
            if n % 20 == 0 or n == len(rows):
                print(f"Checked {n}/{len(rows)} plans", file=sys.stderr, flush=True)
    return runs


def score(members, k, policy):
    weights = np.array([t.repeats for t in members])
    # Reproduce the existing staffed-gate depot control relative to Path.
    # The kit comparisons below use this depot control as their baseline.
    control = 0 if policy == "depot" else 1
    columns = [1 if policy == "depot" else 2 + t.order.jobs.index(t.order.carriers[policy])
               for t in members]
    changes = np.array([t.spill[k, j] - t.spill[k, control] for t, j in zip(members, columns)])
    peak = np.array([t.peak[k, j] - t.peak[k, control] for t, j in zip(members, columns)]) * 10
    volume = changes.sum(axis=1)
    tol = lab.crew.spill_map.TOTAL_TOLERANCE
    savings = np.array([t.clocks[k, 1] - t.clocks[k, j] for t, j in zip(members, columns)])
    if np.any(savings < 0):
        raise ValueError("Kit delayed an alarm")
    saved = savings.sum(axis=1)
    return dict(trials=int(weights.sum()), fasterTrials=int(weights[saved > 0].sum()),
                meanJobSecondsSaved=round(float(np.average(saved, weights=weights)), 6),
                meanDeltaM3=round(float(np.average(volume, weights=weights)), 6),
                meanDeltaMm=round(float(np.average(peak, weights=weights)), 6),
                lowerTotals=int(weights[volume < -tol].sum()), higherTotals=int(weights[volume > tol].sum()),
                higherPeaks=int(weights[peak > 10 * lab.crew.PEAK_TOLERANCE].sum()),
                lowerByOneMm=int(weights[peak <= -1].sum()), higherByOneMm=int(weights[peak >= 1].sum()),
                higherInlets=int(weights[changes.max(axis=1) >= lab.EVENT_M3].sum()))


def aggregate(runs):
    with limits.SNAPSHOT.open(encoding="utf-8", newline="") as f:
        controls = {(r["load"], int(r["reportLagS"]), r["group"]): r for r in csv.DictReader(f)
                    if r["crews"] == "onsite" and r["rule"] == "addOnly"}
    for load, cases in runs.items():
        for group in ("complete", "elsewhere", "onRoute", "all"):
            members = [t for t in cases if group == "all" or checks.group(t) == group]
            for k, lag in enumerate(LAGS):
                if group != "all":
                    ref = controls[load, lag, group]
                    for field, value in score(members, k, "depot").items():
                        if field not in ("fasterTrials", "meanJobSecondsSaved") and str(value) != ref[field]:
                            raise ValueError(f"Depot mismatch {load} {lag} {group} {field}: {value} vs {ref[field]}")
                for policy in POLICIES:
                    yield dict(load=load, group=group, lagS=lag, carrier=policy,
                               **score(members, k, policy))


def render_csv(runs):
    stream = io.StringIO()
    records = list(aggregate(runs))
    writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return stream.getvalue()


def demo_html(runs):
    """Export paired outcomes and public geometry. Never include raw sensor draws."""
    with LOADING.open(encoding="utf-8", newline="") as f:
        costs = list(csv.DictReader(f))
    g = limits.study.geometry()
    delays = sorted({int(row["loadingS"]) for row in costs})
    plans = {}
    data = dict(xy=XY.tolist(), setup=SETUP.tolist(), travel=TRAVEL.tolist(),
                seconds=checks.blind.SECONDS, repeats=checks.REPEATS, lags=LAGS,
                policies=POLICIES, summary=list(aggregate(runs)), costs=costs, cases={})
    for load, trials in runs.items():
        cases = data["cases"][load] = {}
        for t in trials:
            key = f"{t.plan}/{t.missed}"
            if key not in cases:
                if key not in plans:
                    plans[key] = {delay: select_carrier(g, t.order, delay) for delay in delays}
                cases[key] = dict(gates=t.order.gates, jobs=t.order.jobs, sites=t.checks,
                                  selective=plans[key], ready=lab.crew.schedules(t.order.jobs, 0)["ready"],
                                  carriers=t.order.carriers, group=checks.group(t), outcomes=[])
            # Each original job keeps its opening. Only store times at flagged sites.
            cases[key]["outcomes"].append(dict(
                flags=t.flagged, draws=t.repeats, direct=t.direct.tolist(),
                times=t.clocks[:, 1:, list(t.flagged)].tolist(),
                spill=t.spill[:, 1:].sum(axis=-1).tolist(), peak=(t.peak[:, 1:] * 10).tolist()))
    template = HERE / "crew-transfer.template.html"
    return template.read_text(encoding="utf-8").replace(
        "__TRANSFER_DATA__", json.dumps(data, separators=(",", ":"), allow_nan=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--csv", action="store_true", help="Print aggregate results")
    mode.add_argument("--demo", action="store_true", help="Export the verified offline replay")
    args = parser.parse_args()
    runs = experiment()
    actual = render_csv(runs)
    if args.csv:
        print(actual, end="")
        return
    if actual != SNAPSHOT.read_text(encoding="utf-8"):
        raise SystemExit("Transfer results differ from the public snapshot")
    print("PASS staffed-gate depot controls, crew transfer results, pipe and street balances")
    if args.demo:
        output = HERE.parent / ".work" / "TIDE-crew-transfer.html"
        output.parent.mkdir(exist_ok=True)
        output.write_text(demo_html(runs), encoding="utf-8")
        print(output)


if __name__ == "__main__":
    main()
