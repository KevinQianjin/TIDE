"""Offline rain-gauge dispatch study. No policy receives a plant or hidden case."""
import argparse
from collections import Counter
import csv
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
import io
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [str(HERE), str(HERE.parent / "app")]

import crew_loading as loading
from harbour.flood.drawdown import RAIN_SD, WEATHER_AT

tr = loading.tr
checks = tr.checks
study = tr.limits.study
h = tr.h
PENALTY = 10
SNAPSHOT = HERE / "crew-weather.csv"
REMAINING = (35, 50, 65)
POLICIES = ("depot", "first", "wait", *(f"{mode}{p}" for p in REMAINING for mode in ("mean", "local")))
SCENARIOS = (*checks.miss.LOADS, "west", "east")
GAUGE_SEED = 3181


def observations(rain, catchment, plan):
    """Simulate only the gauge port. All orders share the same weather noise."""
    if max(WEATHER_AT) > h.START:
        raise ValueError("Gauge readings after planning time")
    rates = rain[list(WEATHER_AT), None] * catchment / h.A
    rng = np.random.default_rng([GAUGE_SEED, plan])
    return np.round(np.maximum(0., rng.normal(rates, RAIN_SD, (checks.REPEATS, *rates.shape))), 1)


def estimate(samples):
    """Batch the RainEstimate rule over paired readings."""
    if (samples.ndim != 3 or samples.shape[1:] != (len(WEATHER_AT), h.N)
            or not np.isfinite(samples).all() or (samples < 0).any()):
        raise ValueError("Invalid rain readings")
    average = samples.mean(axis=1)
    return np.where(average < 2., 0., np.minimum(180., average))


def inflow(g, rates):
    """Steady inflow assuming upstream branches can each pass their design flow."""
    flow = rates * h.A
    for j in np.argsort(h.Z[:h.N]):
        dest = np.flatnonzero(g.routes[j])
        if dest.size:
            flow[:, dest[0]] += np.minimum(flow[:, j], g.full[j])
    return flow


def pressure(g, flow, percent):
    """Additional discharge in m³/s if a partly restricted pipe were cleared."""
    return np.maximum(0., np.minimum(flow, g.full) - (percent / 100) * g.full)


def forecasts(g, rates):
    # Same total local input, but location information removed.
    average = np.average(rates, weights=h.A, axis=1, keepdims=True)
    fields = (inflow(g, np.broadcast_to(average, rates.shape)), inflow(g, rates))
    return tuple(pressure(g, field, p) for p in REMAINING for field in fields)


def options(order):
    return (None, *sorted(order.jobs, key=lambda i: (order.gates[i], i)))


def timetable(g, order, hits, carrier):
    return loading.schedule(g, order, hits, None if carrier is None else PENALTY, carrier=carrier)


def alternatives(g, order):
    """Give no alarm and each single checked-site alarm equal weight."""
    jobs = options(order)
    gains = np.zeros((len(jobs), h.N))
    for hits in ((), *((i,) for i in order.sites)):
        base = timetable(g, order, hits, None)
        for k, j in enumerate(jobs[1:], 1):
            gains[k] += base - timetable(g, order, hits, j)
    return gains / (len(order.sites) + 1)


def assignments(g, order, signals):
    gains = alternatives(g, order)
    jobs = options(order)
    n = signals[0].shape[0]
    # Compare predicted capacity-seconds saved. Prefer dispatch without a
    # refill on ties, then earlier scheduled openings and lower site ID.
    selected = [np.argmax(np.round(demand @ gains.T, 9), axis=1) for demand in signals]
    wait = tr.select_carrier(g, order, PENALTY)
    return np.column_stack((np.zeros(n, dtype=int), np.ones(n, dtype=int),
                            np.full(n, jobs.index(wait)), *selected))


def storms(source):
    yield from checks.miss.loads(source)
    heavy = study.stress(source)
    for site in study.OUTLETS:
        pulse = h.Pulse(tr.lab.MAX_RAIN, site)
        yield replace(heavy, catchment=h.A * pulse.weights())


def decisions(g, order, signals, readings):
    """Freeze decisions first. Compress repeated paired outcomes for replay."""
    choices = assignments(g, order, signals)
    joined = np.column_stack((choices, readings[:, order.sites]))
    groups, counts = np.unique(joined, axis=0, return_counts=True)
    jobs = options(order)
    for row, count in zip(groups, counts, strict=True):
        carriers = tuple(jobs[j] for j in row[:len(POLICIES)])
        hits = tuple(i for i, hit in zip(order.sites, row[len(POLICIES):], strict=True) if hit)
        yield carriers, hits, int(count)


def run_case(row):
    g = study.geometry()
    plan = int(row["id"])
    orders = [(m, tr.prepare(g, jobs, sites)) for m, jobs, sites in checks.orders_for(g, row) if sites]
    if not orders:
        return {}
    result = {}
    for name, storm in zip(SCENARIOS, storms(tr.lab.storm((row, row))), strict=True):
        rates = estimate(observations(storm.rain, storm.catchment, plan))
        signals = forecasts(g, rates)
        readings = checks.measurements(g, storm.before, plan)
        cases = []
        for missed, order in orders:
            for carriers, hits, count in decisions(g, order, signals, readings):
                clocks = np.stack([timetable(g, order, hits, j) for j in carriers])
                group = "complete" if missed < 0 else "onRoute" if missed in order.sites else "elsewhere"
                cases.append((missed, group, carriers, hits, count, clocks))
        spill, peak = tr.limits.replay(g, storm, np.stack([r[-1] for r in cases]))
        trials = [dict(plan=plan, missed=m, group=group, carriers=carriers, hits=hits, count=count,
                       volume=v.sum(axis=1).tolist(), peak=(p * 10).tolist())
                  for (m, group, carriers, hits, count, _), v, p in zip(cases, spill, peak, strict=True)]
        # One summary per original plan. Do not weight gauge maps by how
        # many work-order variants or distinct alarm patterns that plan has.
        field = np.stack([rates.mean(axis=0), *(s.mean(axis=0) * 1000 for s in signals)])
        result[name] = trials, field
    return result


def experiment():
    if checks.inputs() != json.loads(checks.SNAPSHOT.read_bytes())["inputs"]:
        raise ValueError("Public experiment inputs changed")
    rows = list(tr.lab.crew.other_jets(tr.lab.timing.SOURCE.read_bytes()))
    bank = {k: [] for k in SCENARIOS}
    fields = {k: [] for k in SCENARIOS}
    with ProcessPoolExecutor(max_workers=2) as pool:
        for n, case in enumerate(pool.map(run_case, rows), 1):
            for name, (trials, field) in case.items():
                bank[name].extend(trials)
                fields[name].append(field)
            if n % 20 == 0 or n == len(rows):
                print(f"Checked {n}/{len(rows)} plans", file=sys.stderr, flush=True)
    return bank, {k: np.mean(v, axis=0).tolist() for k, v in fields.items()}


def plan_sensitivity(plans, weights, spill, peak):
    """Keep all variants and sensor draws from one source plan together."""
    ids, index = np.unique(plans, return_inverse=True)
    if len(ids) < 2:
        raise ValueError("Need multiple plans for a leave-one-plan-out range")
    counts = np.bincount(index, weights=weights)
    stats = {"plans": len(ids)}
    for unit, delta in (("M3", spill), ("Mm", peak)):
        sums = np.bincount(index, weights=weights * delta)
        omitted = (sums.sum() - sums) / (counts.sum() - counts)
        stats["equalPlan" + unit] = round(float(np.mean(sums / counts)), 6)
        stats["omitMin" + unit] = round(float(omitted.min()), 6)
        stats["omitMax" + unit] = round(float(omitted.max()), 6)
    return stats


def compare(trials, policy, reference):
    values = np.array([r['count'] for r in trials])
    j, k = POLICIES.index(policy), POLICIES.index(reference)
    chosen = np.array([r['carriers'][j] is not None for r in trials])
    switches = np.array([r['carriers'][j] != r['carriers'][k] for r in trials])
    spill = np.array([r['volume'][j] - r['volume'][k] for r in trials])
    peak = np.array([r['peak'][j] - r['peak'][k] for r in trials])
    more = spill > tr.lab.crew.spill_map.TOTAL_TOLERANCE
    less = spill < -tr.lab.crew.spill_map.TOTAL_TOLERANCE
    deeper = peak > 10 * tr.lab.crew.PEAK_TOLERANCE
    lower = peak < -10 * tr.lab.crew.PEAK_TOLERANCE
    return dict(trials=int(values.sum()), loaded=int(values[chosen].sum()),
                differentCrew=int(values[switches].sum()),
                meanDeltaM3=round(float(np.average(spill, weights=values)), 6),
                meanDeltaMm=round(float(np.average(peak, weights=values)), 6),
                lowerTotals=int(values[less].sum()), higherTotals=int(values[more].sum()),
                lowerPeaks=int(values[lower].sum()), higherPeaks=int(values[deeper].sum()),
                bothLower=int(values[lower & less].sum()), bothHigher=int(values[more & deeper].sum()),
                **plan_sensitivity([r["plan"] for r in trials], values, spill, peak))


def report(bank):
    with loading.SNAPSHOT.open(encoding="utf8", newline="") as f:
        controls = {r["group"]: r for r in csv.DictReader(f) if int(r["loadingS"]) == PENALTY}
    data = []
    for name in SCENARIOS:
        for group, ref in controls.items():
            trials = [r for r in bank[name] if group == "all" or r["group"] == group]
            sums = Counter()
            for r in trials:
                sums[r["plan"], r["missed"]] += r["count"]
            if len(sums) != int(ref['orders']) or set(sums.values()) != {checks.REPEATS}:
                raise ValueError("Incomplete work orders or sensor draws")
            comparisons = [(policy, "depot") for policy in POLICIES[1:]]
            comparisons.extend((f"local{p}", f"mean{p}") for p in REMAINING)
            for policy, baseline in comparisons:
                stats = compare(trials, policy, baseline)
                if name == "stress" and policy in ("first", "wait"):
                    fields = {"meanDeltaM3": "selectiveDeltaM3", "meanDeltaMm": "selectiveDeltaMm",
                              "higherTotals": "selectiveHigherTotals", "higherPeaks": "selectiveHigherPeaks"}
                    for metric, alternate in fields.items():
                        field = metric if policy == "first" else alternate
                        if str(stats[metric]) != ref[field]:
                            raise ValueError(f"{name} {group} {policy} {metric} {stats[metric]} vs {ref[field]}")
                data.append(dict(load=name, group=group, policy=policy, baseline=baseline, **stats))
    return data


def verify_pairs(bank):
    """Hold the chosen crews fixed across hidden losses, and alarms fixed across rain."""
    def counts(name, field):
        result = Counter()
        for trial in bank[name]:
            result[trial["plan"], trial["missed"], tuple(trial[field])] += trial["count"]
        return result

    for a, b in (("recorded", "lossOnly"), ("rainOnly", "stress")):
        if counts(a, "carriers") != counts(b, "carriers"):
            raise ValueError("Hidden loss changed a pre-dispatch decision")
    for a, b in (("recorded", "rainOnly"), ("stress", "lossOnly"), ("stress", "west"), ("stress", "east")):
        if counts(a, "hits") != counts(b, "hits"):
            raise ValueError("Inspection draws differ across rainfall settings")


def render_csv(bank):
    verify_pairs(bank)
    rows = report(bank)
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def demo_html(bank, fields):
    data = dict(fields=fields, results=report(bank), remaining=REMAINING,
                plans=len({r["plan"] for r in bank["recorded"]}), repeats=checks.REPEATS,
                jobs=POLICIES, loading=PENALTY, links=study.LINKS.tolist())
    template = (HERE / "crew-weather.template.html").read_text(encoding="utf-8")
    return template.replace("__WEATHER_DATA__", json.dumps(data, separators=(",", ":"), allow_nan=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--csv", action="store_true", help="Print public paired comparisons")
    mode.add_argument("--demo", action="store_true", help="Write the verified offline viewer")
    args = parser.parse_args()
    bank, fields = experiment()
    actual = render_csv(bank)
    if args.csv:
        print(actual, end="")
        return
    if actual != SNAPSHOT.read_text(encoding="utf-8"):
        raise SystemExit("Weather replay differs from the public results")
    print("PASS loading controls, matched sensors, weather comparisons and water balances")
    if args.demo:
        output = HERE.parent / ".work" / "TIDE-crew-weather.html"
        output.parent.mkdir(exist_ok=True)
        output.write_text(demo_html(bank, fields), encoding="utf-8")
        print(output)


if __name__ == "__main__":
    main()
