"""Offline crew release experiment using the public paired timing study."""
import argparse
import csv
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys
from typing import NamedTuple

import numpy as np

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [str(HERE), str(HERE.parent / "app")]

import dispatch_delay as timing
import spill_map
from harbour.flood.forecast import EVENT_M3, SAMPLE, WAIT, joint_error
from harbour.flood.hydro import DEST, HORIZON, N, code, route
from harbour.flood.maintenance import Method
from harbour.flood.terrain import DT, streets

SNAPSHOT = HERE / "crew-order.json"
PLANS = ("together", "outlet", "ready")
OUTLET = tuple(i for i in range(N) if DEST[i] == N or DEST[DEST[i]] == N)
PEAK_TOLERANCE = 1e-7


def schedules(targets, inspection):
    """Only recorded targets and public geometry enter the release rules."""
    if (not targets or len(set(targets)) != len(targets)
            or any(type(i) is not int or not 0 <= i < N for i in targets)
            or type(inspection) is not int or inspection < 0):
        raise ValueError("Invalid crew plan")
    ready = {i: inspection + Method("jet", i).delay for i in targets}
    finish = inspection + Method("jet", targets[0], targets[1:]).delay
    if finish != max(ready.values()):
        raise ValueError("Group timing must match the last crew")
    together = dict.fromkeys(targets, finish)
    outlet = together.copy()
    for i in targets:
        if i in OUTLET:
            # A feeder waits for its downstream crew if that pipe is targeted.
            outlet[i] = max(ready[i], ready.get(int(DEST[i]), 0))
    return dict(together=together, outlet=outlet, ready=ready)


class Replay(NamedTuple):
    pipes: object
    surface: object


def staged(plant, at, rain, release):
    """Stitch pipe histories at release boundaries, then solve the streets once."""
    if (not release or any(type(i) is not int or not 0 <= i < N
            or type(t) is not int or not 0 < t < HORIZON or t % DT
            for i, t in release.items())):
        raise ValueError("Invalid release time or site")
    times = sorted(set(release.values()))
    timeline = rain[at:at + HORIZON + 1]
    if len(timeline) != HORIZON + 1 or at % DT:
        raise ValueError("Incomplete replay window")
    initial = plant.pipes
    checkpoint = (initial.volume[at], initial.flow[at], initial.spill[at])
    parts = []
    for start, stop in zip([0, *times], [*times, HORIZON], strict=True):
        active = tuple(i for i, t in release.items() if t <= start)
        # route() derives capacity from the original cases each time. Reapply
        # the cumulative set exactly once, never add recovery to a previous gain.
        options = {}
        if active:
            method = Method("jet", active[0], active[1:])
            options = dict(clear=method.site, additional=method.additional, restore=method.restore)
        part = route(plant.cases, timeline[start:stop + 1], elapsed=at + start,
                     checkpoint=checkpoint, catchment=initial.catchment, **options)
        checkpoint = part.volume[-1], part.flow[-1], part.spill[-1]
        parts.append(part)

    def join(field):
        # Index zero of a continuation is the preceding interval's saved state.
        return np.concatenate([getattr(parts[0], field), *(getattr(p, field)[1:] for p in parts[1:])])

    pipes = replace(parts[0], rain=timeline, volume=join("volume"), flow=join("flow"),
                    spill=join("spill"), after=parts[-1].after, delay=times[0])
    surface = streets(pipes, checkpoint=plant.surface.depth[at // DT], sample=SAMPLE)
    errors = (pipes.budget_error()[1], surface.relative, joint_error(pipes, surface)[1])
    if not all(np.isfinite(e) and e < 1e-8 for e in errors):
        raise ValueError("Failed staged water balance")
    return Replay(pipes, surface)


def run_case(pair, weather):
    early, full = pair
    at = timing.START + timing.SECONDS * int(early["visits"])
    inspection = timing.SECONDS * (int(full["visits"]) - int(early["visits"]))
    targets = tuple(map(int, full["targets"].split()))
    plans = schedules(targets, inspection)
    plant = timing.plant_for(early)
    rain = timing.future_rain(plant.boundary, at, *weather)
    wait = timing.rollout(plant, at, WAIT, rain=rain)
    outcomes = {key: [] for key in PLANS}
    for extra in timing.DELAYS:
        action = timing.TimedJet("jet", targets[0], targets[1:], inspection + extra)
        group = timing.rollout(plant, at, action, rain=rain)
        for key, schedule in plans.items():
            release = {i: t + extra for i, t in schedule.items()}
            if max(release.values()) != action.delay:
                raise ValueError("Changed the final clearance time")
            run = group if key == "together" else staged(plant, at, rain, release)
            before = slice(None, min(release.values()) + 1)
            frames = slice(None, min(release.values()) // DT + 1)
            if (not np.array_equal(run.pipes.volume[before], wait.pipes.volume[before])
                    or not np.array_equal(run.pipes.spill[before], wait.pipes.spill[before])
                    or not np.array_equal(run.surface.series[frames], wait.surface.series[frames])
                    or not np.array_equal(run.pipes.after, group.pipes.after)):
                raise ValueError("Changed pre-release flow or final capacity")
            result = timing.score(run)
            if result.clogs_left:
                raise ValueError("Not all recorded repairs completed")
            outcomes[key].append(result)
    return timing.score(wait), outcomes


def metrics(control, scores, group):
    spill = spill_map.volumes(scores)
    change = spill - control
    rising = change >= EVENT_M3
    peak = np.array([s.peak_cm for s in scores])
    baseline = np.array([s.peak_cm for s in group])
    total = spill.sum(axis=1)
    reference = spill_map.volumes(group)
    return dict(meanSpillM3=round(float(total.mean()), 6), meanPeakCm=round(float(peak.mean()), 6),
                worstIncreaseM3=round(float(change.max(initial=0)), 6),
                localIncreases=int(rising.any(axis=1).sum()),
                higherPeaks=int((peak > baseline + PEAK_TOLERANCE).sum()),
                higherTotals=int((total > reference.sum(axis=1) + spill_map.TOTAL_TOLERANCE).sum()),
                higherInlets=int(((spill - reference) >= EVENT_M3).any(axis=1).sum()))


def summarize(results, reference, inlet_map):
    control = spill_map.volumes([s for s, _ in results])
    if spill_map.means(control) != inlet_map["noRepair"]:
        raise ValueError("Changed untreated inlet volumes")
    rows = []
    for idx, (extra, expected, local) in enumerate(zip(
            timing.DELAYS, reference["delays"], inlet_map["delays"], strict=True)):
        scores = {key: [r[key][idx] for _, r in results] for key in PLANS}
        group = scores["together"]
        row = {key: metrics(control, plan, group) for key, plan in scores.items()}
        if (extra != expected["extraSeconds"]
                or any(row["together"][m] != expected[m] for m in ("meanPeakCm", "meanSpillM3"))
                or dict(extraSeconds=extra, **spill_map.compare(control, spill_map.volumes(group))) != local):
            raise ValueError("Changed simultaneous repair results")
        rows.append(dict(extraSeconds=extra, **row))
    return rows


def experiment(raw):
    base = json.loads(timing.SNAPSHOT.read_bytes())
    rain = json.loads(timing.RAIN_SNAPSHOT.read_bytes())
    network = json.loads(spill_map.SNAPSHOT.read_bytes())
    digest = sha256(raw).hexdigest()
    pairs = list(timing.pairs(raw))
    if (any(r["sourceSha256"] != digest for r in (base, rain, network))
            or len(pairs) != network["cases"] or len(pairs) != base["cases"]):
        raise ValueError("Unexpected service sample")
    waves = {k: Counter() for k in PLANS}
    for early, full in pairs:
        inspection = timing.SECONDS * (int(full["visits"]) - int(early["visits"]))
        for key, plan in schedules(tuple(map(int, full["targets"].split())), inspection).items():
            waves[key].update(plan.values())

    settings = []
    references = [dict(base, intensityPercent=100), *rain["variants"]]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for weather, ref, local in zip([timing.ORIGINAL, *timing.VARIANTS], references,
                                       network["settings"], strict=True):
            if any((r["rainEndSeconds"], r["intensityPercent"]) != weather for r in (ref, local)):
                raise ValueError("Mismatched weather settings")
            results = list(pool.map(run_case, pairs, [weather] * len(pairs)))
            rows = summarize(results, ref, local)
            settings.append(dict(rainEndSeconds=weather[0], intensityPercent=weather[1], delays=rows))

    return dict(synthetic=True, sourceSha256=digest, cases=len(pairs), thresholdM3=EVENT_M3,
                outlet=[code(i) for i in OUTLET],
                waves={k: [list(pair) for pair in sorted(v.items())] for k, v in waves.items()}, settings=settings)


def other_jets(raw):
    """Freeze the rules and use the remaining recorded jet decisions once each."""
    waits = {full["id"] for _, full in timing.pairs(raw)}
    for row in csv.DictReader(raw.decode("utf-8").splitlines()):
        if row["policy"] == "pulsed" and row["id"] not in waits and row["option"] == "jet":
            if not row["targets"] or sorted(row["targets"].split()) != sorted(row["estimated"].split()):
                raise ValueError("Expected recorded jet targets")
            yield row


def other_case(row):
    # Start at the recorded dispatch. All visits have already taken place.
    plant = timing.plant_for(row)
    at = timing.START + timing.SECONDS * int(row["visits"])
    targets = tuple(map(int, row["targets"].split()))
    plans = schedules(targets, 0)
    group = timing.score(timing.rollout(plant, at, Method("jet", targets[0], targets[1:])))
    untreated = timing.score(timing.rollout(plant, at, WAIT))
    if (abs(untreated.peak_cm - float(row["untreatedCm"])) > PEAK_TOLERANCE
            or abs(group.peak_cm - float(row["afterCm"])) > PEAK_TOLERANCE
            or group.clogs_left != int(row["remaining"])):
        raise ValueError("Could not reproduce the recorded service case")
    results = {}
    for key, release in plans.items():
        if release == plans["together"]:
            results[key] = group
        else:
            results[key] = timing.score(staged(plant, at, plant.boundary, release))
        if results[key].clogs_left != group.clogs_left:
            raise ValueError("Changed the repair outcome")
    return untreated, results, {k: v != plans["together"] for k, v in plans.items()}


def check_other_jets(raw):
    if sha256(raw).hexdigest() != json.loads(SNAPSHOT.read_bytes())["sourceSha256"]:
        raise ValueError("Changed service sample")
    with ProcessPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(other_case, other_jets(raw)))
    control = spill_map.volumes([u for u, _, _ in results])
    scores = {k: [s[k] for _, s, _ in results] for k in PLANS}
    plans = {}
    for key in PLANS:
        changed = np.array([c[key] for _, _, c in results])
        row = metrics(control, scores[key], scores["together"])
        row["changedSchedules"] = int(changed.sum())
        # Descriptive subsets use each rule's own target lists. The paired
        # Together baseline must be restricted to the very same storms.
        for name, mask in (("changed", changed), ("unchanged", ~changed)):
            if not mask.any():
                continue
            def means(plan):
                subset = [scores[plan][i] for i in np.flatnonzero(mask)]
                return dict(meanSpillM3=round(float(np.mean([s.spill_m3 for s in subset])), 6),
                            meanPeakCm=round(float(np.mean([s.peak_cm for s in subset])), 6))
            row[name] = dict(cases=int(mask.sum()), together=means("together"), selected=means(key))
        plans[key] = row
    return dict(sourceSha256=sha256(raw).hexdigest(), cases=len(results), plans=plans)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--json", action="store_true", help="Print only the public aggregate")
    options.add_argument("--other-jets", action="store_true", help="Check the other recorded jet plans")
    args = parser.parse_args()
    if args.other_jets:
        print(json.dumps(check_other_jets(timing.SOURCE.read_bytes()), allow_nan=False, indent=2))
        return
    data = experiment(timing.SOURCE.read_bytes())
    if args.json:
        print(json.dumps(data, allow_nan=False))
    elif data != json.loads(SNAPSHOT.read_bytes()):
        raise SystemExit("Crew order results differ from the preview")
    else:
        print(f"PASS {data['cases']} storms, {len(data['settings'])} rain settings, "
              f"{len(timing.DELAYS)} delays, {len(PLANS)} schedules, timing and inlet controls, "
              "final capacities and water balance")


if __name__ == "__main__":
    main()
