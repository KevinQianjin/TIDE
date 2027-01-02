"""Cost of loading one refill before dispatch. Combined stress and prompt reports only."""
import argparse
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

import crew_transfer as tr

checks = tr.checks
limits = tr.limits
PENALTIES = (0, 5, 10, 15, 20, 30)
SNAPSHOT = tr.LOADING


def schedule(g, order, hits, penalty, *, carrier=None):
    """Use None for no refill. Even an unused refill delays its carrier."""
    if penalty is not None and (type(penalty) is not int or penalty < 0 or penalty % tr.DT):
        raise ValueError("Loading time must be a nonnegative street step")
    if len(set(hits)) != len(hits) or not set(hits) <= set(order.sites):
        raise ValueError("Unexpected alarm")
    # Freeze the carrier and inspection route before delaying any jobs.
    if carrier is None:
        carrier = order.carriers["first"]
    elif carrier not in order.jobs or penalty is None:
        raise ValueError("Expected an original crew with a refill")
    ready = tr.lab.crew.schedules(order.jobs, 0)["ready"]
    if penalty is not None:
        ready[carrier] += penalty
    base = checks.path(g, ready)
    gates = {j: int(base[j]) for j in order.jobs}
    report = len(order.sites) * checks.blind.SECONDS
    result = limits.mobilize(gates, hits, report, "reuse")
    if penalty is not None:
        result, _ = tr.transfer(gates, hits, report, carrier, result)
    for i, t in result.items():
        base[i] = t
    return base


@dataclass(frozen=True)
class Outcome:
    key: tuple
    group: str
    count: int
    packed: tuple
    faster: tuple
    volume: np.ndarray
    peak: np.ndarray


def paired(g, order, hits, carriers):
    """Recompute every dispatch, including the loading penalty on unused kits."""
    depot = schedule(g, order, hits, None)
    always = [schedule(g, order, hits, p) for p in PENALTIES]
    selective = []
    for p, j in zip(PENALTIES, carriers, strict=True):
        selected = depot if j is None else schedule(g, order, hits, p, carrier=j)
        if np.any(selected > depot) or any(selected[i] != t for i, t in order.gates.items()):
            raise ValueError("Selective assignment changed a gate or delayed an alarm")
        selective.append(selected)
    return np.stack([depot, *always, *selective])


def evaluate(g, row):
    orders = [q for q in checks.orders_for(g, row) if q[2]]
    if not orders:
        return []
    prepared = {}
    for missed, jobs, sites in orders:
        order = tr.prepare(g, jobs, sites)
        prepared[missed] = order, tuple(tr.select_carrier(g, order, p) for p in PENALTIES)
    storm = limits.study.stress(tr.lab.storm((row, row)))
    readings = checks.measurements(g, storm.before, int(row["id"]))
    cases = []
    for missed, _, sites, hits, count in checks.alarm_sets(orders, readings):
        order, carriers = prepared[missed]
        clocks = paired(g, order, hits, carriers)
        group = "complete" if missed < 0 else "onRoute" if missed in sites else "elsewhere"
        packed = tuple(j is not None for j in carriers)
        faster = tuple((clocks[-len(PENALTIES):] < clocks[0]).any(axis=1))
        cases.append(((int(row["id"]), missed), group, count, packed, faster, clocks))
    spill, peak = limits.replay(g, storm, np.stack([a[-1] for a in cases]))
    return [Outcome(*case[:-1], v.sum(axis=1), p * 10)
            for case, v, p in zip(cases, spill, peak, strict=True)]


def aggregate(data):
    with tr.SNAPSHOT.open(encoding="utf-8", newline="") as f:
        reference = {r["group"]: r for r in csv.DictReader(f) if
                     (r["load"], r["lagS"], r["carrier"]) == ("stress", "0", "first")}
    for group in ("all", "complete", "elsewhere", "onRoute"):
        subset = [r for r in data if r.group == group or group == "all"]
        weights = np.array([r.count for r in subset])
        volume = np.stack([r.volume for r in subset])
        peak = np.stack([r.peak for r in subset])
        orders = len({r.key for r in subset})
        if weights.sum() != orders * checks.REPEATS:
            raise ValueError("Incomplete alarm bank")
        for k, delay in enumerate(PENALTIES, 1):
            dv = volume[:, k] - volume[:, 0]
            dp = peak[:, k] - peak[:, 0]
            stats = dict(trials=int(weights.sum()),
                         meanDeltaM3=round(float(np.average(dv, weights=weights)), 6),
                         meanDeltaMm=round(float(np.average(dp, weights=weights)), 6),
                         higherTotals=int(weights[dv > tr.lab.crew.spill_map.TOTAL_TOLERANCE].sum()),
                         higherPeaks=int(weights[dp > 10 * tr.lab.crew.PEAK_TOLERANCE].sum()))
            if delay == 0 and any(str(value) != reference[group][key] for key, value in stats.items()):
                raise ValueError(f"Zero loading delay differs from crew-transfer.csv for {group}")
            alternative = k + len(PENALTIES)
            dv = volume[:, alternative] - volume[:, 0]
            dp = peak[:, alternative] - peak[:, 0]
            packed = {r.key for r in subset if r.packed[k-1]}
            yield dict(group=group, loadingS=delay, **stats, orders=orders, packedOrders=len(packed),
                       fasterTrials=sum(r.count for r in subset if r.faster[k-1]),
                       selectiveDeltaM3=round(float(np.average(dv, weights=weights)), 6),
                       selectiveDeltaMm=round(float(np.average(dp, weights=weights)), 6),
                       selectiveHigherTotals=int(weights[dv > tr.lab.crew.spill_map.TOTAL_TOLERANCE].sum()),
                       selectiveHigherPeaks=int(weights[dp > 10 * tr.lab.crew.PEAK_TOLERANCE].sum()))


def experiment():
    if checks.inputs() != json.loads(checks.SNAPSHOT.read_bytes())["inputs"]:
        raise ValueError("Recheck inputs changed")
    g = limits.study.geometry()
    rows = tr.lab.crew.other_jets(tr.lab.timing.SOURCE.read_bytes())
    data = [case for row in rows for case in evaluate(g, row)]
    records = list(aggregate(data))
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return stream.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", action="store_true", help="Print public loading-time results")
    if parser.parse_args().csv:
        print(experiment(), end="")
    elif experiment() != SNAPSHOT.read_text(encoding="utf-8"):
        raise SystemExit("Loading results differ from the snapshot")
    else:
        print("PASS zero-delay controls, loading costs, pipe and street balances")
