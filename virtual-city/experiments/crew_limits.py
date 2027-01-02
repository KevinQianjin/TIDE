"""Replay delayed inspection reports with reserve crews or the original crew pool."""
import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from heapq import heapify, heapreplace
import io
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [str(HERE), str(HERE.parent / "app")]

import crew_rechecks as checks

study = checks.study
lab = checks.lab
h = checks.h
LAGS = (0, 30, 60, 120)
STAFF = ("reserve", "reuse")
SETTINGS = tuple(product(LAGS, STAFF))
SNAPSHOT = HERE / "crew-limits.csv"
# The west entrance and speed match forecast.Action.delay. Reused crews
# return to the entrance before a fresh jet dispatch, rounded up by street step.
RETURN = np.ceil(np.linalg.norm(h.XZ[:h.N] - [-140, 64], axis=1) / 5 / study.DT).astype(int) * study.DT
DURATION = tuple(lab.crew.Method("jet", i).delay for i in range(h.N))


def mobilize(ready, flagged, report, staff):
    """Schedule extra work from the report onward. Original jobs are committed."""
    if staff not in STAFF or set(ready) & set(flagged) or len(set(flagged)) != len(flagged):
        raise ValueError("Invalid follow-up assignment")
    if staff == "reserve":
        return {i: report + DURATION[i] for i in flagged}
    # A crew can leave once the physical job is ready. The gate may stay
    # closed remotely after departure. A crew cannot service two jobs at once.
    free = [t + int(RETURN[i]) for i, t in ready.items()]
    heapify(free)
    result = {}
    for i in sorted(flagged, key=lambda j: (len(study.downstream(j)), j)):
        result[i] = max(report, free[0]) + DURATION[i]
        heapreplace(free, result[i] + int(RETURN[i]))
    return result


def respond(g, ready, original, flagged, report, staff):
    """An opening at the report tick has already happened and cannot be deferred."""
    extra = mobilize(ready, flagged, report, staff)
    keep = original.copy()
    for site, finish in extra.items():
        keep[site] = finish
    revise = checks.path(g, ready | extra)
    opened = original <= report
    revise[opened] = original[opened]
    if np.any(revise[~opened] <= report) or max(extra.values(), default=0) >= h.HORIZON:
        raise ValueError("Follow-up outside the available window")
    return revise, keep


def schedules(g, jobs, sites, flagged):
    if not set(flagged) <= set(sites) or set(sites) & set(jobs):
        raise ValueError("Only alarms from checked sites can trigger work")
    ready = lab.crew.schedules(jobs, 0)["ready"]
    base = checks.path(g, ready)
    together = np.where(base <= h.HORIZON, max(ready.values()), base)
    clocks = []
    for lag, staff in SETTINGS:
        report = len(sites) * checks.blind.SECONDS + lag
        delayed = np.where(base <= h.HORIZON, base + report, base)
        # The serial control starts the entire original order at report time.
        later = {i: t + report for i, t in ready.items()}
        serial = checks.path(g, later | mobilize(later, flagged, report, staff))
        revise, keep = respond(g, ready, base, flagged, report, staff)
        clocks.append((base, together, delayed, serial, revise, keep))
    return np.stack(clocks)


def replay(g, storm, clocks):
    """Solve distinct physical release schedules in bounded batches."""
    release = clocks.reshape(-1, h.N) + storm.at
    # A jet on a clear pipe has no hydraulic effect. It still consumes a
    # crew and can affect the other clocks, all calculated before this step.
    release[:, storm.before == storm.after] = len(storm.rain)
    unique, index = np.unique(release, axis=0, return_inverse=True)
    outputs = [checks.miss.replay(g, storm, unique[i:i+48]) for i in range(0, len(unique), 48)]
    which = index.reshape(clocks.shape[:-1])
    return tuple(np.concatenate(group)[which] for group in zip(*outputs))


def run_case(row):
    g = study.geometry()
    plan = int(row["id"])
    orders = [order for order in checks.orders_for(g, row) if order[2]]
    if not orders:
        return None
    source = lab.storm((row, row))
    result = {}
    for name, storm in zip(checks.miss.LOADS, checks.miss.loads(source), strict=True):
        flags = checks.measurements(g, storm.before, plan)
        decisions = [(plan, missed, sites, hits, count, schedules(g, jobs, sites, hits))
                     for missed, jobs, sites, hits, count in checks.alarm_sets(orders, flags)]
        spill, peak = replay(g, storm, np.stack([d[-1] for d in decisions]))
        result[name] = [checks.Trial(*d, s, p) for d, s, p in zip(decisions, spill, peak, strict=True)]
    return result


def experiment(*, progress=False):
    if checks.inputs() != json.loads(checks.SNAPSHOT.read_bytes())["inputs"]:
        raise ValueError("Downstream inspection inputs changed")
    rows = list(lab.crew.other_jets(lab.timing.SOURCE.read_bytes()))
    cases = []
    if progress:
        print(f"Replaying {len(rows)} public plans across {len(SETTINGS)} settings...", file=sys.stderr, flush=True)
    with ProcessPoolExecutor(max_workers=2) as pool:
        for n, case in enumerate(pool.map(run_case, rows), 1):
            if case is not None:
                cases.append(case)
            if progress and (n % 20 == 0 or n == len(rows)):
                print(f"Checked {n}/{len(rows)} plans", file=sys.stderr, flush=True)
    return {load: [row for case in cases for row in case[load]] for load in checks.miss.LOADS}


def at_setting(runs, index):
    return {load: [replace(t, clocks=t.clocks[index], spill=t.spill[index], peak=t.peak[index])
                   for t in trials] for load, trials in runs.items()}


def aggregate(runs):
    """Reproduce the complete immediate-report study before comparing the other settings."""
    reference = json.loads(checks.SNAPSHOT.read_bytes())
    if checks.summarize(at_setting(runs, SETTINGS.index((0, "reserve")))) != reference:
        raise ValueError("Immediate-report control differs from crew-rechecks.json")
    for index, (lag, staff) in enumerate(SETTINGS):
        for load, trials in at_setting(runs, index).items():
            for group in ("complete", "elsewhere", "onRoute"):
                members = [t for t in trials if checks.group(t) == group]
                stats = checks.score(members)
                for rule in ("delayOnly", "serial", "overlap", "addOnly", "addOnlyVsOverlap"):
                    yield dict(load=load, reportLagS=lag, crews=staff, group=group, rule=rule,
                               trials=stats["trials"], **stats[rule])


def render_csv(runs):
    records = list(aggregate(runs))
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return stream.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--csv", action="store_true", help="Print public sensitivity results")
    mode.add_argument("--demo", action="store_true", help="Build the extended timeline after verification")
    args = parser.parse_args()
    runs = experiment(progress=True)
    actual = render_csv(runs)
    if args.csv:
        print(actual, end="")
        return
    if actual != SNAPSHOT.read_text(encoding="utf-8"):
        raise SystemExit("Crew availability results differ from the snapshot")
    print(f"PASS inspection baseline, {len(SETTINGS)} delay and crew settings, "
          f"{len(runs)} loads, basin and street balances")
    if args.demo:
        output = HERE.parent / ".work" / "TIDE-crew-limits.html"
        output.parent.mkdir(exist_ok=True)
        page = checks.demo_html(runs, {"inputs": checks.inputs()}, settings=SETTINGS)
        output.write_text(page, encoding="utf-8")
        print(output)


if __name__ == "__main__":
    main()
