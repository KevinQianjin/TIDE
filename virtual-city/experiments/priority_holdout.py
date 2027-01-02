"""Independent synthetic challenge for the frozen downstream priority rules."""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import csv
from itertools import combinations, product
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [str(HERE), str(HERE.parent / "app")]

import crew_priority as priority

weather = priority.weather
checks = priority.checks
lab = priority.tr.lab
h = weather.h
LOADS = dict(west=weather.study.OUTLETS[0], east=weather.study.OUTLETS[1], uniform=h.CLEAR)
SEVERE = 60
LOSSES = (0, 15, 20, SEVERE)
PER_PAIR = 12
STREAMS = 4
FIRST_KEY = 100000
SNAPSHOT = HERE / "priority-holdout.csv"


def sample(g, source):
    """Balance all inspected pairs without using alarm readings or replay outcomes."""
    targets = {tuple(sorted(map(int, r["targets"].split()))) for r in source}
    previous = {tuple(sorted(set(t) - set(removed))) for t in targets
                for size in range(3) for removed in combinations(t, size)}
    candidates = defaultdict(list)
    for size in range(2, h.N):
        for jobs in combinations(range(h.N), size):
            if jobs in previous:
                continue
            sites = checks.choose(g, jobs, jobs)
            for a, b in combinations(sites, 2):
                masks = {tuple(sorted(jobs + extra)) for extra in ((), (a,), (b,), (a, b))}
                if not masks & targets:
                    candidates[a, b].append((jobs, sites, masks))
    rng = np.random.default_rng(22107)
    chosen, reserved = [], set()
    for pair in sorted(candidates, key=lambda k: (len(candidates[k]), k)):
        entries = candidates[pair]
        count = 0
        for index in rng.permutation(len(entries)):
            jobs, sites, masks = entries[index]
            if reserved & masks:
                continue
            reserved.update(masks)
            chosen.append((len(chosen), jobs, pair, sites))
            count += 1
            if count == PER_PAIR:
                break
        if count != PER_PAIR:
            raise ValueError("Insufficient disjoint cases for an inspected pair")
    return chosen


def variants(jobs, pair):
    """Swap the severe restriction between checked sites. Equal losses occur once."""
    for loss in LOSSES:
        for main, other in ([pair] if loss == SEVERE else [pair, pair[::-1]]):
            before = np.ones(h.N)
            before[[*jobs, main]] = 1 - SEVERE / 100
            before[other] = 1 - loss / 100
            yield loss, before


def storm_for(jobs, centre, before):
    at = h.START + (len(jobs) + 1) * checks.blind.SECONDS
    pulse = h.Pulse(lab.MAX_RAIN, centre)
    rain = h.rain_line(pulse, at + h.HORIZON)
    if SEVERE / 100 > lab.crew.Method("jet", 0).restore:
        raise ValueError("A successful jet must clear each restriction")
    return lab.Storm(at, rain, h.A * pulse.weights(), before, np.ones(h.N),
                     np.full((1, h.N), len(rain), dtype=int))


def forecast_choices(g, order, storm, key):
    readings = weather.observations(storm.rain, storm.catchment, key)
    picks = weather.assignments(g, order, weather.forecasts(g, weather.estimate(readings)))
    return picks[:, [weather.POLICIES.index(f"local{p}") for p in weather.REMAINING]]


def grouped(sites, meters, forecasts):
    """Compress matching reports, retaining weights by forecast and noise stream."""
    counts = defaultdict(lambda: np.zeros((len(weather.REMAINING), STREAMS), dtype=int))
    for stream, (scores, picks) in enumerate(zip(meters, forecasts, strict=True)):
        for k, choices in enumerate(picks.T):
            for j, hits, top, strong, n in priority.reports(sites, scores, choices):
                counts[j, hits, top, strong][k, stream] += n
    return counts


def run_case(case):
    index, jobs, pair, sites = case
    g = weather.study.geometry()
    order = priority.tr.prepare(g, jobs, sites)
    carriers = weather.options(order)
    keys = range(FIRST_KEY + index * STREAMS, FIRST_KEY + (index + 1) * STREAMS)
    # Forecasting uses weather alone. Hold each carrier and both noise sources
    # fixed across loss changes and reversals of the inspected pair.
    predictions = {}
    for load, centre in LOADS.items():
        clean = storm_for(jobs, centre, np.ones(h.N))
        predictions[load] = [forecast_choices(g, order, clean, key) for key in keys]
    schedules, results = {}, []
    for loss, before in variants(jobs, pair):
        meters = [checks.meter_scores(g, before, key) for key in keys]
        for load, centre in LOADS.items():
            trials = []
            for report, counts in grouped(sites, meters, predictions[load]).items():
                j, hits, top, strong = report
                if report not in schedules:
                    schedules[report] = priority.dispatch(g, order, carriers[j], hits, top, strong)[2]
                clocks = schedules[report]
                trials.append(dict(hits=hits, clocks=clocks.tolist(), weights=counts.tolist()))
            if trials:
                storm = storm_for(jobs, centre, before)
                clocks = np.stack([t["clocks"] for t in trials])
                spill, peak = priority.limits.replay(g, storm, clocks)
                for t, v, p in zip(trials, spill, peak, strict=True):
                    t.update(volume=v.sum(axis=1).tolist(), peak=(10 * p).tolist())
            # Include empty sets in the denominator even if no draw raised two alarms.
            results.append((load, loss, trials))
    return results


def experiment():
    if checks.inputs() != json.loads(checks.SNAPSHOT.read_bytes())["inputs"]:
        raise ValueError("Public experiment inputs changed")
    source = list(lab.crew.other_jets(lab.timing.SOURCE.read_bytes()))
    if any(int(row["id"]) >= FIRST_KEY for row in source):
        raise ValueError("Noise keys overlap the previous experiment")
    cases = sample(weather.study.geometry(), source)
    with ProcessPoolExecutor(max_workers=2) as pool:
        results = []
        for n, result in enumerate(pool.map(run_case, cases), 1):
            results.extend(result)
            if n % PER_PAIR == 0:
                print(f"Checked {n}/{len(cases)} unseen work orders", file=sys.stderr, flush=True)
    return results


def report(results):
    cohorts = defaultdict(list)
    for load, loss, trials in results:
        cohorts[load, loss].append(trials)
    rows = []
    for load in LOADS:
        for loss in LOSSES:
            cases = cohorts[load, loss]
            draws = len(cases) * checks.REPEATS * STREAMS
            for k, percent in enumerate(weather.REMAINING):
                trials = [dict(t, count=sum(t["weights"][k]), streams=t["weights"][k])
                          for group in cases for t in group if any(t["weights"][k])]
                for rule in priority.RULES[1:]:
                    for cap in priority.CAPS:
                        stats = priority.compare(trials, rule, cap, draws)
                        # Each stream has the same number of total draws, but may
                        # have a different number of simultaneous alarms.
                        worse = [0] * STREAMS
                        for t in trials:
                            j, _ = priority.resolve(t, rule, cap)
                            if (t["volume"][j] - t["volume"][0] > lab.crew.spill_map.TOTAL_TOLERANCE
                                    or t["peak"][j] - t["peak"][0] > 10 * lab.crew.PEAK_TOLERANCE):
                                for stream, n in enumerate(t["streams"]):
                                    worse[stream] += n
                        if sum(worse) != stats["moreSpill"] + stats["higherPeak"] - stats["bothHigher"]:
                            raise ValueError("Paired counts disagree across noise streams")
                        rows.append(dict(load=load, loss=loss, remaining=percent, rule=rule,
                                         capS="none" if cap is None else cap, scenarios=len(cases),
                                         **stats, eitherHigher=sum(worse), minPerStream=min(worse),
                                         maxPerStream=max(worse)))
    return rows


def demo_html(rows):
    data = dict(rows=rows, caps=priority.CAPS, rules=priority.RULES[1:], loads=list(LOADS),
                losses=LOSSES, remaining=weather.REMAINING, streams=STREAMS)
    template = (HERE / "priority-holdout.template.html").read_text(encoding="utf-8")
    return template.replace("__HOLDOUT_DATA__", json.dumps(data, separators=(",", ":"), allow_nan=False))


def published():
    """Read the tracked aggregates without running or certifying the simulation."""
    def value(name, raw):
        if name in ("rule", "load") or (name == "capS" and raw == "none"):
            return raw
        return float(raw) if "Delta" in name else int(raw)

    with SNAPSHOT.open(encoding="utf-8", newline="") as stream:
        rows = [{k: value(k, s) for k, s in r.items()} for r in csv.DictReader(stream)]
    keys = {(r["load"], r["loss"], r["remaining"], r["rule"], r["capS"]) for r in rows}
    expected = set(product(LOADS, LOSSES, weather.REMAINING, priority.RULES[1:],
                           ("none" if cap is None else cap for cap in priority.CAPS)))
    if keys != expected or len(rows) != len(expected):
        raise ValueError("Published comparisons are missing or duplicated")
    return rows


def write_demo(rows):
    output = HERE.parent / ".work" / "TIDE-priority-holdout.html"
    output.parent.mkdir(exist_ok=True)
    output.write_text(demo_html(rows), encoding="utf-8")
    print(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--csv", action="store_true", help="Print paired results")
    mode.add_argument("--demo", action="store_true", help="Write the verified offline viewer")
    mode.add_argument("--preview", action="store_true", help="View the published CSV without running the solver")
    args = parser.parse_args()
    if args.preview:
        print("Preview of published results. Simulation skipped.")
        write_demo(published())
        return
    rows = report(experiment())
    actual = priority.render_csv(rows)
    if args.csv:
        print(actual, end="")
        return
    if actual != SNAPSHOT.read_text(encoding="utf-8"):
        raise SystemExit("Unseen priority comparisons differ from public results")
    print(f"PASS {len(rows)} comparisons on unseen orders, noise counts and water balances")
    if args.demo:
        write_demo(rows)


if __name__ == "__main__":
    main()
