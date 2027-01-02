"""Paid downstream rechecks before or during crew travel. Offline replay only."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [str(HERE), str(HERE.parent / "app")]

import missed_clogs as miss
from harbour.flood import blind, drawdown

study = miss.study
lab = study.lab
h = study.h
SNAPSHOT = HERE / "crew-rechecks.json"
RULES = ("path", "together", "delayOnly", "serial", "overlap", "addOnly")
SEED = 2027
REPEATS = 4096
THRESHOLD = 3.5


def drawdowns(g, diameters, factors):
    """Isolated standard test on the selected layout, one trace per site in mm."""
    heights = np.vstack((h.RATIOS * diameters, h.Z[:h.N])).T.ravel()
    # Use the same 80% initial fill and discharge curve as the service test.
    # Keep the interpolation offset in the stored volumes throughout.
    v = g.volume.reshape(h.N, -1)[:, drawdown.FILL].copy()
    initial = np.interp(v, g.volume, heights)
    samples = []
    for t in range(1, drawdown.STEPS + 1):
        q = np.interp(v, g.volume, g.rate) * factors
        v -= np.minimum(v - g.offset, q)
        if t in drawdown.TIMES:
            samples.append(initial - np.interp(v, g.volume, heights))
    return np.stack(samples, axis=1) * 1000


def alarm_scores(samples, normal, sd):
    """One-sided service test using only observed levels and clean calibration."""
    direction = normal / sd
    z = (normal - samples) / sd
    return (z * direction).sum(axis=-1) / np.linalg.norm(direction, axis=-1)


def alarms(samples, normal, sd):
    return alarm_scores(samples, normal, sd) >= THRESHOLD


def meter_scores(g, before, plan):
    normal = drawdowns(g, study.DIAMETERS, np.ones(h.N))
    actual = drawdowns(g, study.DIAMETERS, before)
    sd = np.maximum(1., .032 * normal[:, -1:])
    # Match noise by plan, repeat and site across loads and work-order variants.
    rng = np.random.default_rng([SEED, plan])
    sample = np.round(rng.normal(actual, sd, (REPEATS, *normal.shape)), 1)
    return alarm_scores(sample, normal, sd)


def measurements(g, before, plan):
    return meter_scores(g, before, plan) >= THRESHOLD


def choose(g, jobs, visits):
    """Choose sites before observing any new readings, using only the original order."""
    group, path, _, _ = miss.schedule(g, 0, jobs, visits)
    sites = tuple(sorted({k for i in jobs if path[i] < group[i] for k in study.downstream(i)}))
    counts = Counter(visits)
    local = len(visits) + len(sites)
    if (any(counts[i] >= 3 for i in sites) or blind.FIXED + local * blind.COST > blind.CREDITS
            or (local + 1) * blind.SECONDS > blind.LIMIT):
        raise ValueError("Insufficient inspection budget")
    return sites


def path(g, times):
    """Apply the Path rule to public crew readiness times."""
    capacity = lab.capacity_schedule(g, times)
    clock = np.full(h.N, h.HORIZON + 1)
    for i in times:
        hold = any(j in times for j in study.downstream(i))
        clock[i] = max(times.values()) if hold else capacity[i]
    return clock


def dispatch(g, jobs, checks, flagged):
    """Release clocks relative to the original order. All checks finish as one batch."""
    if not set(flagged) <= set(checks) or set(checks) & set(jobs):
        raise ValueError("Unexpected extra work")
    delay = len(checks) * blind.SECONDS
    ready = lab.crew.schedules(jobs, 0)["ready"]
    if delay > min(ready.values()):
        raise ValueError("A crew could reopen before the readings arrive")
    combined = (*jobs, *flagged)
    extra = lab.crew.schedules(combined, delay)["ready"]

    base = path(g, ready)
    together = np.where(base <= h.HORIZON, max(ready.values()), base)
    delayed = np.where(base <= h.HORIZON, base + delay, base)
    # During an overlapping inspection the original crews keep their start.
    # The additional crews depart only after all readings have arrived.
    # Isolate the effect of revising the original schedule. The additional
    # crews start at exactly the same time and open their own sites when ready.
    added = base.copy()
    for i in flagged:
        added[i] = extra[i]
    return np.stack((base, together, delayed, path(g, extra), path(g, extra | ready), added))


@dataclass(frozen=True)
class Trial:
    plan: int
    missed: int
    checks: tuple
    flagged: tuple
    repeats: int
    clocks: np.ndarray
    spill: np.ndarray
    peak: np.ndarray
    fallback: tuple = ()


def alarm_sets(orders, flags):
    """Group repeated readings using only the paid sites for each order."""
    for missed, jobs, checks in orders:
        masks, counts = np.unique(flags[:, checks], axis=0, return_counts=True)
        for mask, count in zip(masks, counts, strict=True):
            flagged = tuple(i for i, hit in zip(checks, mask, strict=True) if hit)
            yield missed, jobs, checks, flagged, int(count)


def outcomes(g, storm, plan, orders, flags):
    decisions = [(plan, missed, checks, flagged, count, dispatch(g, jobs, checks, flagged))
                 for missed, jobs, checks, flagged, count in alarm_sets(orders, flags)]
    release = np.stack([d[-1] for d in decisions]) + storm.at
    spill, peak = miss.replay(g, storm, release)
    return [Trial(*d, s, p) for d, s, p in zip(decisions, spill, peak, strict=True)]


def orders_for(g, row):
    targets = tuple(map(int, row["targets"].split()))
    visits = tuple(map(int, row["scans"].split()))
    if len(visits) + 1 != int(row["visits"]):
        raise ValueError("Inspection history changed")
    for missed in (-1, *targets):
        jobs = tuple(i for i in targets if i != missed)
        if jobs:
            yield missed, jobs, choose(g, jobs, visits)


def run_case(row):
    g = study.geometry()
    plan = int(row["id"])
    orders = [order for order in orders_for(g, row) if order[2]]
    if not orders:
        return None
    original = lab.storm((row, row))
    result = {}
    for name, storm in zip(miss.LOADS, miss.loads(original), strict=True):
        flags = measurements(g, storm.before, plan)
        result[name] = outcomes(g, storm, plan, orders, flags)
    return result


def experiment():
    identity = study.inputs()
    if identity != json.loads(miss.SNAPSHOT.read_bytes())["inputs"]:
        raise ValueError("Missed-clog inputs changed")
    rows = list(lab.crew.other_jets(lab.timing.SOURCE.read_bytes()))
    with ProcessPoolExecutor(max_workers=2) as pool:
        cases = [c for c in pool.map(run_case, rows) if c is not None]
    return {load: [v for case in cases for v in case[load]] for load in miss.LOADS}


def inputs():
    return dict(outfalls=study.inputs(), seed=SEED, repeats=REPEATS, threshold=THRESHOLD,
                seconds=blind.SECONDS, localCost=blind.COST / 10, credits=blind.CREDITS / 10,
                jetCost=lab.crew.Method("jet", 0).cost)


def group(t):
    if t.missed == -1:
        return "complete"
    return "onRoute" if t.missed in t.checks else "elsewhere"


def score(trials):
    """Count paired comparisons, weighted by the number of readings producing each alarm set."""
    weights = np.array([t.repeats for t in trials])
    spill = np.array([t.spill for t in trials])
    peak = np.array([t.peak for t in trials])
    total = spill.sum(axis=2)
    summary = dict(
        trials=int(weights.sum()),
        recovered=sum(t.repeats for t in trials if t.missed in t.flagged),
        unnecessaryJobs=sum(t.repeats * len(set(t.flagged) - {t.missed}) for t in trials))
    comparisons = [(name, name, "path") for name in RULES[1:]]
    comparisons += [("addOnlyVsTogether", "addOnly", "together"),
                    ("addOnlyVsOverlap", "addOnly", "overlap")]
    for name, selected, control in comparisons:
        j, k = RULES.index(selected), RULES.index(control)
        delta = total[:, j] - total[:, k]
        depth = (peak[:, j] - peak[:, k]) * 10
        local = (spill[:, j] - spill[:, k]).max(axis=1)
        tol = lab.crew.spill_map.TOTAL_TOLERANCE
        summary[name] = dict(
            meanDeltaM3=round(float(np.average(delta, weights=weights)), 6),
            meanDeltaMm=round(float(np.average(depth, weights=weights)), 6),
            lowerTotals=int(weights[delta < -tol].sum()), higherTotals=int(weights[delta > tol].sum()),
            higherPeaks=int(weights[depth > 10 * lab.crew.PEAK_TOLERANCE].sum()),
            lowerByOneMm=int(weights[depth <= -1].sum()), higherByOneMm=int(weights[depth >= 1].sum()),
            higherInlets=int(weights[local >= lab.EVENT_M3].sum()))
    return summary


def summarize(runs):
    """Count unaffected work orders explicitly and score only those eligible for a check."""
    rows = list(lab.crew.other_jets(lab.timing.SOURCE.read_bytes()))
    g = study.geometry()
    eligible = {}
    skipped = Counter()
    for row in rows:
        for site, _, checks in orders_for(g, row):
            if checks:
                eligible[int(row["id"]), site] = checks
            else:
                skipped["complete" if site == -1 else "omitted"] += 1
    output = dict(inputs=inputs(), noChecks=dict(skipped),
                  noCrew=sum(len(r["targets"].split()) == 1 for r in rows),
                  orders=len(eligible), checks=sum(map(len, eligible.values())), loads={})
    for load in miss.LOADS:
        counts = Counter()
        for t in runs[load]:
            key = t.plan, t.missed
            if t.checks != eligible[key]:
                raise ValueError("Inspection list changed with the load")
            counts[key] += t.repeats
        if counts.keys() != eligible.keys() or set(counts.values()) != {REPEATS}:
            raise ValueError("Incomplete noise replay")
        output["loads"][load] = {
            name: score([t for t in runs[load] if group(t) == name])
            for name in ("complete", "elsewhere", "onRoute")}
    return output


def demo_html(runs, summary, *, settings=None):
    """Include local paired trials only in the generated offline file."""
    data = dict(rules=RULES, inputs=summary["inputs"], cases={})
    if settings is not None:
        data["settings"] = settings
    for load, trials in runs.items():
        choices = data["cases"][load] = {}
        for t in trials:
            key = f"{t.plan}/{t.missed}"
            item = choices.setdefault(key, dict(checks=t.checks, outcomes=[]))
            fields = dict(count=t.repeats, flags=t.flagged)
            clocks, spill, peak = t.clocks, t.spill, t.peak
            if settings is not None:
                # Store repeated timetables only once within a storm and alarm set.
                clocks, first, inverse = np.unique(clocks.reshape(-1, h.N), axis=0,
                                                   return_index=True, return_inverse=True)
                fields["index"] = inverse.reshape(len(settings), len(RULES)).tolist()
                fields["fallback"] = t.fallback
                spill, peak = spill.reshape(-1, h.N)[first], peak.ravel()[first]
            item["outcomes"].append(dict(**fields, peak=(peak * 10).tolist(), spill=spill.tolist(),
                                         seconds=np.where(clocks <= h.HORIZON, clocks, -1).tolist()))
    template = (HERE / "crew-rechecks.template.html").read_text(encoding="utf-8")
    payload = json.dumps(data, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    return template.replace("__RECHECKS__", payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--json", action="store_true", help="Print public aggregates")
    mode.add_argument("--check-inputs", action="store_true", help="Check inputs without replaying")
    mode.add_argument("--demo", action="store_true", help="Write an offline timeline after verification")
    args = parser.parse_args()
    if args.check_inputs:
        if inputs() != json.loads(SNAPSHOT.read_bytes())["inputs"]:
            raise SystemExit("Inspection replay inputs changed")
        print("PASS public inputs, layout, inspection costs and noise settings")
        return
    runs = experiment()
    result = summarize(runs)
    if args.json:
        print(json.dumps(result, indent=2, allow_nan=False))
    elif result != json.loads(SNAPSHOT.read_bytes()):
        raise SystemExit("Inspection replay differs from the snapshot")
    else:
        print(f"PASS {result['orders']} eligible orders, {result['checks']} checks, "
              f"{REPEATS} noise draws per order, {len(miss.LOADS)} loads, basin and street balances")
        if args.demo:
            output = HERE.parent / ".work" / "TIDE-rechecks.html"
            output.parent.mkdir(exist_ok=True)
            output.write_text(demo_html(runs, result), encoding="utf-8")
            print(output)


if __name__ == "__main__":
    main()
