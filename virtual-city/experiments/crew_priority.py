"""Offline dispatch when several downstream inspections raise alarms together."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv
import io
from itertools import combinations
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [str(HERE), str(HERE.parent / "app")]

import crew_weather as weather

tr = weather.tr
checks = weather.checks
limits = tr.limits
ACTUAL = 5
RULES = ("outfall", "feeder", "signal", "single")
STRONG = 2 * checks.THRESHOLD
CAPS = (0, 15, 30, 45, 60, None)
SNAPSHOT = HERE / "crew-priority.csv"


def outfall_key(site):
    return len(weather.study.downstream(site)), site


def feeder_first(gates, hits):
    """Follow the earliest opening upstream gate to its first active alarm."""
    for job in sorted(gates, key=lambda j: (gates[j], j)):
        for site in weather.study.downstream(job):
            if site in hits:
                return site
    return min(hits, key=outfall_key)


def reports(sites, readings, choices):
    """Return only simultaneous alarms. No uninspected readings enter ranking."""
    checked = sorted(sites, key=outfall_key)
    samples = readings[:, checked]
    flagged = samples >= checks.THRESHOLD
    multiple = np.flatnonzero(flagged.sum(axis=1) >= 2)
    # Equal scores retain the original outfall priority.
    strongest = samples[multiple].argmax(axis=1)
    strong = (samples[multiple] >= STRONG).sum(axis=1)
    keys = np.column_stack((choices[multiple], strongest, strong, flagged[multiple]))
    groups, counts = np.unique(keys, axis=0, return_counts=True)
    for row, count in zip(groups, counts, strict=True):
        hits = tuple(i for i, bit in zip(checked, row[3:], strict=True) if bit)
        yield int(row[0]), hits, checked[row[1]], int(row[2]), int(count)


def dispatch(g, order, carrier, hits, strongest, strong):
    """Use a fixed carrier, a prompt report and a staffed gate at every job."""
    if (not 0 <= strong <= len(hits) or strongest not in hits or len(set(hits)) != len(hits)
            or not set(hits) <= set(order.sites)):
        raise ValueError("Expected distinct alarms and a leading signal on the checked route")
    report = len(order.sites) * checks.blind.SECONDS
    start = weather.timetable(g, order, (), carrier, ACTUAL)
    gates = {j: int(start[j]) for j in order.jobs}
    original = min(hits, key=outfall_key)
    leads = (original, feeder_first(gates, hits), strongest, strongest if strong == 1 else original)
    clocks = np.tile(start, (len(RULES), 1))
    direct = []
    for k, lead in enumerate(leads):
        depot = limits.mobilize(gates, hits, report, "reuse", lead=lead)
        result, target = depot, -1
        if carrier is not None:
            result, target = tr.transfer(gates, hits, report, carrier, depot, lead=lead)
        if set(result) != set(hits) or any(not report < t <= depot[j] for j, t in result.items()):
            raise ValueError("A repair missed its own queue's depot deadline")
        for site, t in result.items():
            clocks[k, site] = t
        direct.append(target)
    if not np.array_equal(clocks[0], weather.timetable(g, order, hits, carrier, ACTUAL)):
        raise ValueError("Outfall priority differs from the fixed-assignment control")
    return leads, direct, clocks


def pair_orders(g, row):
    """Re-run the existing inspection choice with each pair removed."""
    targets = tuple(map(int, row["targets"].split()))
    visits = tuple(map(int, row["scans"].split()))
    for pair in combinations(targets, 2):
        jobs = tuple(i for i in targets if i not in pair)
        if not jobs:
            yield pair, None, "noCrew"
            continue
        try:
            sites = checks.choose(g, jobs, visits)
        except ValueError as exc:
            if str(exc) != "Insufficient inspection budget":
                raise
            yield pair, None, "budget"
            continue
        if not sites:
            yield pair, None, "noChecks"
            continue
        yield pair, tr.prepare(g, jobs, sites), "checked"


def work_orders(g, row):
    orders = []
    for m, jobs, sites in checks.orders_for(g, row):
        if sites:
            group = "complete" if m < 0 else "onRoute" if m in sites else "elsewhere"
            orders.append((group, () if m < 0 else (m,), tr.prepare(g, jobs, sites)))
    for pair, order, status in pair_orders(g, row):
        if status == "checked":
            orders.append(("pair", pair, order))
    return orders


def run_case(row):
    g = weather.study.geometry()
    plan = int(row["id"])
    orders = work_orders(g, row)
    if not orders:
        return {}
    result = {}
    for name, storm in zip(weather.SCENARIOS, weather.storms(tr.lab.storm((row, row))), strict=True):
        rates = weather.estimate(weather.observations(storm.rain, storm.catchment, plan))
        signals = weather.forecasts(g, rates)
        readings = checks.meter_scores(g, storm.before, plan)
        trials, totals = [], Counter()
        for group, missed, order in orders:
            picks = weather.assignments(g, order, signals)
            jobs = weather.options(order)
            for percent in weather.REMAINING:
                choices = picks[:, weather.POLICIES.index(f"local{percent}")]
                totals[percent, group, "orders"] += 1
                totals[percent, group, "loaded"] += int(np.count_nonzero(choices))
                for j, hits, top, strong, count in reports(order.sites, readings, choices):
                    carrier = jobs[j]
                    leads, direct, clocks = dispatch(g, order, carrier, hits, top, strong)
                    trials.append(dict(plan=plan, missed=missed, group=group, percent=percent,
                                       hits=hits, count=count, carrier=carrier, leads=leads, strong=strong,
                                       direct=direct, clocks=clocks))
        # Zero or one alarm gives exactly the same timetable for every rule.
        # Keep those draws in the all-orders denominator without solving them again.
        if trials:
            spill, peak = limits.replay(g, storm, np.stack([t["clocks"] for t in trials]))
            for t, v, p in zip(trials, spill, peak, strict=True):
                t.update(volume=v.sum(axis=1).tolist(), peak=(10 * p).tolist(), clocks=t["clocks"].tolist())
        result[name] = trials, totals
    return result


def experiment():
    if checks.inputs() != json.loads(checks.SNAPSHOT.read_bytes())["inputs"]:
        raise ValueError("Public experiment inputs changed")
    source = list(tr.lab.crew.other_jets(tr.lab.timing.SOURCE.read_bytes()))
    bank = {name: [] for name in weather.SCENARIOS}
    totals = Counter()
    with ProcessPoolExecutor(max_workers=2) as pool:
        for n, result in enumerate(pool.map(run_case, source), 1):
            for name, (trials, counts) in result.items():
                bank[name].extend(trials)
                for key, value in counts.items():
                    totals[name, *key] += value
            if n % 40 == 0 or n == len(source):
                print(f"Checked {n}/{len(source)} plans", file=sys.stderr, flush=True)
    return bank, totals


def resolve(trial, rule, cap):
    """Keep the whole original schedule if even one alarm would exceed the limit."""
    if cap is not None and (type(cap) is not int or cap < 0):
        raise ValueError("Expected a nonnegative delay limit")
    index = RULES.index(rule)
    original, candidate = trial["clocks"][0], trial["clocks"][index]
    delay = max(candidate[i] - original[i] for i in trial["hits"])
    if cap is not None and delay > cap:
        return 0, True
    return index, False


def compare(trials, rule, cap, total):
    """All changes are paired against the original outfall-first schedule."""
    counts = Counter()
    maximum = 0
    volume, peak = 0., 0.
    spill_tol = tr.lab.crew.spill_map.TOTAL_TOLERANCE
    peak_tol = 10 * tr.lab.crew.PEAK_TOLERANCE
    for t in trials:
        n = t["count"]
        index, rejected = resolve(t, rule, cap)
        base = t["clocks"][0]
        changes = [t["clocks"][index][i] - base[i] for i in t["hits"]]
        maximum = max(maximum, max(changes))
        dv = t["volume"][index] - t["volume"][0]
        dp = t["peak"][index] - t["peak"][0]
        volume += n * dv
        peak += n * dp
        counts["multi"] += n
        for key, condition in (
            ("fallback", rejected), ("changed", any(changes)),
            ("later", max(changes) > 0), ("earlier", min(changes) < 0),
            ("lessSpill", dv < -spill_tol), ("moreSpill", dv > spill_tol),
            ("lowerPeak", dp < -peak_tol), ("higherPeak", dp > peak_tol),
            ("bothLower", dv < -spill_tol and dp < -peak_tol),
            ("bothHigher", dv > spill_tol and dp > peak_tol),
        ):
            counts[key] += n * int(condition)
    n = counts["multi"]
    if not 0 < n <= total:
        raise ValueError("Invalid simultaneous alarm count")
    return dict(trials=total, **counts, maxDelayS=maximum,
                multiDeltaM3=round(volume / n, 6), multiDeltaMm=round(peak / n, 6),
                allDeltaM3=round(volume / total, 9), allDeltaMm=round(peak / total, 9))


def report(bank, totals):
    with weather.SPEED_SNAPSHOT.open(encoding="utf-8", newline="") as f:
        controls = [r for r in csv.DictReader(f) if r["baseline"] == "depot"
                    and int(r["plannedS"]) == weather.PENALTY and int(r["actualS"]) == ACTUAL]
    required = {(name, pct, group) for name in weather.SCENARIOS for pct in weather.REMAINING
                for group in ("complete", "onRoute", "elsewhere", "all")}
    keys = {(r["load"], int(r["policy"].removeprefix("local")), r["group"]) for r in controls}
    if keys != required or len(controls) != len(required):
        raise ValueError("Missing or duplicate weather controls")
    result = []
    for ref in controls:
        name, group = ref["load"], ref["group"]
        percent = int(ref["policy"].removeprefix("local"))
        groups = ("complete", "onRoute", "elsewhere") if group == "all" else (group,)
        orders = sum(totals[name, percent, g, "orders"] for g in groups)
        loaded = sum(totals[name, percent, g, "loaded"] for g in groups)
        if orders * checks.REPEATS != int(ref["trials"]) or loaded != int(ref["loaded"]):
            raise ValueError("Checked orders or pre-dispatch refill choices changed")
        if group != "all":
            continue
        for pair in (False, True):
            subset = [t for t in bank[name] if t["percent"] == percent and (t["group"] == "pair") == pair]
            count = totals[name, percent, "pair", "orders"] if pair else orders
            for rule in RULES[1:]:
                for cap in CAPS:
                    stats = compare(subset, rule, cap, count * checks.REPEATS)
                    result.append(dict(load=name, remaining=percent, cohort="pair" if pair else "original",
                                       rule=rule, capS="none" if cap is None else cap, orders=count, **stats))
    return result


def render_csv(rows):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def demo_html(bank, rows):
    data = dict(rows=rows, cases=bank, caps=CAPS, rules=RULES, loads=weather.SCENARIOS,
                remaining=weather.REMAINING, repeats=checks.REPEATS,
                planned=weather.PENALTY, actual=ACTUAL)
    template = (HERE / "crew-priority.template.html").read_text(encoding="utf-8")
    return template.replace("__PRIORITY_DATA__", json.dumps(data, separators=(",", ":"), allow_nan=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--csv", action="store_true", help="Print paired priority results")
    mode.add_argument("--demo", action="store_true", help="Write the verified offline viewer")
    args = parser.parse_args()
    bank, totals = experiment()
    rows = report(bank, totals)
    actual = render_csv(rows)
    if args.csv:
        print(actual, end="")
        return
    if actual != SNAPSHOT.read_text(encoding="utf-8"):
        raise SystemExit("Priority comparisons differ from the public results")
    print(f"PASS {len(rows)} priority comparisons, carrier controls, depot deadlines and water balances")
    if args.demo:
        output = HERE.parent / ".work" / "TIDE-crew-priority.html"
        output.parent.mkdir(exist_ok=True)
        output.write_text(demo_html(bank, rows), encoding="utf-8")
        print(output)


if __name__ == "__main__":
    main()
