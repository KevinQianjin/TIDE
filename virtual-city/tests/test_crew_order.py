"""Check staged crew timing against the original solver and a continuous simulation."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pytest

from harbour.flood.forecast import SAMPLE, joint_error
from harbour.flood.hydro import (FULL, HORIZON, MAXIMUM, N, OFF, RATE, ROUTE, VOL,
                                 factors, route)
from harbour.flood.terrain import DT, streets

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
try:
    import crew_order as study
finally:
    sys.path.pop(0)

timing = study.timing
raw = timing.SOURCE.read_bytes()
pairs = list(timing.pairs(raw))


def test_schedules_preserve_the_recorded_plan_and_last_finish():
    assert study.OUTLET == (6, 9, 10, 11)
    for early, full in pairs:
        targets = tuple(map(int, full["targets"].split()))
        inspect = timing.SECONDS * (int(full["visits"]) - int(early["visits"]))
        plans = study.schedules(targets, inspect)
        finish = inspect + timing.Method("jet", targets[0], targets[1:]).delay
        for times in plans.values():
            assert set(times) == set(targets) and max(times.values()) == finish
            for site, t in times.items():
                assert inspect + timing.Method("jet", site).delay <= t <= finish
        for i, t in plans["outlet"].items():
            if i not in study.OUTLET:
                assert t == finish
            elif 10 in targets:
                assert t >= plans["outlet"][10]
        assert plans == study.schedules(targets[::-1], inspect)

    # D10 is ready before D11. Only a recorded D11 target holds it back.
    assert study.schedules((9, 10, 3), 90)["outlet"][9] == 165
    assert study.schedules((9, 3), 90)["outlet"][9] == 155
    single = study.schedules((10,), 90)
    assert single["outlet"] == single["ready"] == single["together"] == {10: 165}
    for targets in ((9, 10, 3), (9, 3), (10,)):
        variants = study.schedules(targets, 90)
        assert len({max(plan.values()) for plan in variants.values()}) == 1
    for bad in ((), (0, 0), (N,), (-1,), (True,)):
        with pytest.raises(ValueError):
            study.schedules(bad, 90)


def test_descriptive_subsets_partition_recorded_targets_and_reconcile_with_full_means():
    data = json.loads((ROOT / "experiments" / "crew-subsets.json").read_bytes())
    assert data["sourceSha256"] == hashlib.sha256(raw).hexdigest()
    plans = [study.schedules(tuple(map(int, r["targets"].split())), 0) for r in study.other_jets(raw)]
    assert len(plans) == data["cases"]
    for name in ("outlet", "ready"):
        row = data["plans"][name]
        count = sum(plan[name] != plan["together"] for plan in plans)
        assert count == row["changedSchedules"] == row["changed"]["cases"]
        assert row["unchanged"]["cases"] == len(plans) - count
        assert row["unchanged"]["selected"] == row["unchanged"]["together"]
        for field in ("meanSpillM3", "meanPeakCm"):
            for key, ref in (("selected", row), ("together", data["plans"]["together"])):
                total = sum(row[k][key][field] * row[k]["cases"] for k in ("changed", "unchanged"))
                assert abs(total / len(plans) - ref[field]) <= 1e-6


def test_other_jets_exclude_exploratory_storms_and_start_at_recorded_dispatch():
    rows = list(study.other_jets(raw))
    identifiers = {r["id"] for r in rows}
    assert len(rows) == len(identifiers) == 240
    assert identifiers.isdisjoint(r["id"] for _, r in pairs)
    assert all(r["policy"] == "pulsed" and r["option"] == "jet" for r in rows)
    # One target needs no staging. Check a multi-site plan that does change too.
    for row in (rows[0], rows[5]):
        untreated, scores, changed = study.other_case(row)
        assert abs(untreated.peak_cm - float(row["untreatedCm"])) <= study.PEAK_TOLERANCE
        assert abs(scores["together"].peak_cm - float(row["afterCm"])) <= study.PEAK_TOLERANCE
        assert changed["outlet"] == changed["ready"] == (row is rows[5])
        assert not changed["together"]


def fixture():
    early, full = max(pairs, key=lambda p: float(p[0]["afterCm"]))
    at = timing.START + int(early["visits"]) * timing.SECONDS
    inspect = int(full["visits"]) * timing.SECONDS + timing.START - at
    targets = tuple(map(int, full["targets"].split()))
    return timing.plant_for(early), at, inspect, targets


def test_one_wave_equals_existing_jet_routing_and_preserves_checkpoint():
    plant, at, inspect, targets = fixture()
    action = timing.TimedJet("jet", targets[0], targets[1:], inspect)
    group = timing.rollout(plant, at, action)
    snapshot = plant.pipes.volume.copy()
    run = study.staged(plant, at, plant.boundary, dict.fromkeys(targets, action.delay))
    for field in ("volume", "flow", "spill", "after"):
        np.testing.assert_array_equal(getattr(run.pipes, field), getattr(group.pipes, field))
    np.testing.assert_array_equal(run.surface.depth, group.surface.depth)
    np.testing.assert_array_equal(run.surface.series, group.surface.series)
    np.testing.assert_array_equal(plant.pipes.volume, snapshot)
    for bad in ({}, {N: 100}, {1: HORIZON}, {1: -5}, {2: 126}, {2: 100.}):
        with pytest.raises(ValueError):
            study.staged(plant, at, plant.boundary, bad)


@pytest.mark.parametrize("plan,weather,extra", [
    ("ready", (270, 100), 0), ("outlet", (210, 50), 80), ("outlet", (330, 100), 30),
    ("ready", (330, 75), 120),
])
def test_stages_match_uninterrupted_per_second_flow_from_storm_onset(plan, weather, extra):
    plant, at, inspect, targets = fixture()
    release = {i: t + extra for i, t in study.schedules(targets, inspect)[plan].items()}
    rain = timing.future_rain(plant.boundary, at, *weather)
    result = study.staged(plant, at, rain, release)

    # One continuous recurrence, no slicing at change times or cached water.
    # Set each repaired fraction once on the second AFTER its completion.
    pipes = route(plant.cases, rain[:at + HORIZON + 1], catchment=plant.pipes.catchment)
    switch = np.full(N, at + HORIZON + 1)
    for i, t in release.items():
        switch[i] = at + t
    before = factors(plant.cases)
    restored = np.minimum(1., before + timing.Method("jet", targets[0]).restore)
    for second in range(1, at + HORIZON + 1):
        last = pipes.volume[second - 1]
        fraction = np.where(second > switch, restored, before)
        q = np.minimum(last, np.interp(last + OFF, VOL, RATE) * fraction)
        level = last - q + rain[second] * pipes.catchment + q @ ROUTE
        pipes.flow[second] = q
        pipes.spill[second] = np.maximum(0., level - MAXIMUM)
        pipes.volume[second] = np.minimum(MAXIMUM, level)
    surface = streets(pipes, sample=DT)
    for field in ("volume", "flow", "spill"):
        np.testing.assert_array_equal(getattr(result.pipes, field), getattr(pipes, field)[at:])
    np.testing.assert_array_equal(result.pipes.after, fraction * FULL)
    np.testing.assert_array_equal(result.surface.series, surface.series[at // DT:])
    np.testing.assert_array_equal(result.surface.depth, surface.depth[at // DT::SAMPLE // DT])
    assert joint_error(result.pipes, result.surface)[1] < 1e-8


def test_local_increases_and_higher_peaks_use_different_controls():
    def score(peak, a, b):
        volumes = np.zeros(N)
        volumes[:2] = a, b
        return timing.Score(peak, a + b, 0, volumes)
    control = study.spill_map.volumes([score(1, 0, 1), score(2, 0, 1)])
    joint = [score(1, .5, .5), score(2, 0, .4)]
    plan = [score(1.1, .3, .3), score(1.9, .009, .4)]
    metrics = study.metrics(control, plan, joint)
    assert metrics["worstIncreaseM3"] == .3 and metrics["localIncreases"] == 1
    assert metrics["higherPeaks"] == metrics["higherTotals"] == 1
    assert metrics["higherInlets"] == 0


def test_all_published_comparisons_match_the_original_timing_and_wave_counts():
    data = json.loads(study.SNAPSHOT.read_bytes())
    base = json.loads(timing.SNAPSHOT.read_bytes())
    rain = json.loads(timing.RAIN_SNAPSHOT.read_bytes())
    assert data["sourceSha256"] == hashlib.sha256(raw).hexdigest()
    assert data["cases"] == len(pairs) and data["synthetic"] is True
    assert data["outlet"] == ["D07", "D10", "D11", "D12"]
    for key in study.PLANS:
        waves = data["waves"][key]
        assert waves == sorted(waves)
        assert sum(n for _, n in waves) == sum(len(f["targets"].split()) for _, f in pairs)
        assert waves[-1][0] == base["lastFinishSeconds"]
    refs = [dict(base, intensityPercent=100), *rain["variants"]]
    for setting, ref in zip(data["settings"], refs, strict=True):
        for key in ("rainEndSeconds", "intensityPercent"):
            assert setting[key] == ref[key]
        for row, expected in zip(setting["delays"], ref["delays"], strict=True):
            assert row["extraSeconds"] == expected["extraSeconds"]
            for metric in ("meanSpillM3", "meanPeakCm"):
                assert row["together"][metric] == expected[metric]
            for plan in study.PLANS:
                values = row[plan]
                assert min(values.values()) >= 0
                for key in ("localIncreases", "higherPeaks", "higherTotals", "higherInlets"):
                    assert values[key] <= data["cases"]
    first = data["settings"][0]["delays"][0]
    assert first["outlet"]["meanSpillM3"] < first["together"]["meanSpillM3"]
    assert first["outlet"]["worstIncreaseM3"] < first["together"]["worstIncreaseM3"]
    assert first["ready"]["worstIncreaseM3"] > first["together"]["worstIncreaseM3"]
