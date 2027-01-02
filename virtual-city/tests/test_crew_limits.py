"""Causality and staffing checks for the offline downstream report experiment."""
import csv
from dataclasses import replace
from itertools import combinations
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
try:
    import crew_limits as limits
finally:
    sys.path.pop(0)

checks = limits.checks
study = limits.study
lab = limits.lab
rows = list(lab.crew.other_jets(lab.timing.SOURCE.read_bytes()))


def test_depot_trip_and_staffing_queue():
    # Round the return journey to a street step using the published entrance.
    for i, position in enumerate(limits.h.XZ[:limits.h.N]):
        seconds = np.linalg.norm(position - [-140, 64]) / 5
        assert limits.RETURN[i] - study.DT < seconds <= limits.RETURN[i]
        assert limits.RETURN[i] % study.DT == 0
    # The only crew is ready at D05 at 55 s and returns at 70 s.
    # The outlet goes first, then that crew must return before D09.
    assert limits.mobilize({4: 55}, (8, 9), 20, "reuse") == {9: 135, 8: 210}
    assert limits.mobilize({4: 55}, (9, 8), 20, "reserve") == {8: 70, 9: 85}
    assert limits.mobilize({4: 55, 8: 50}, (10, 9), 20, "reuse") == {9: 125, 10: 145}
    assert limits.mobilize({4: 55}, (9,), 100, "reuse") == {9: 165}


def test_reports_at_or_after_reopening_cannot_rewrite_history():
    g = study.geometry()
    ready = {0: 70, 8: 50}
    original = checks.path(g, ready)
    before, _ = limits.respond(g, ready, original, (9,), 45, "reserve")
    same, keep = limits.respond(g, ready, original, (9,), 50, "reserve")
    after, _ = limits.respond(g, ready, original, (9,), 55, "reserve")
    assert before[8] == 110 and same[8] == after[8] == 50
    assert same[0] == 115 and keep[0] == 70
    assert same[9] == keep[9] == 115
    with pytest.raises(ValueError, match="assignment"):
        limits.mobilize(ready, (0,), 50, "reuse")
    with pytest.raises(ValueError, match="alarms"):
        limits.schedules(g, (0, 8), (9,), (10,))


def test_staffed_gates_break_circular_wait_without_dropping_work():
    # Plan 250. The remote schedule needs both crews at their gates and
    # a crew at D10 at the same time if the gates need physical attendance.
    g = study.geometry()
    clocks, fallback = limits.plan_order(g, (0, 8), (9,), (9,))
    remote = limits.SETTINGS.index((0, "reuse"))
    onsite = limits.SETTINGS.index((0, "onsite"))
    late = limits.SETTINGS.index((60, "onsite"))
    sites = [0, 8, 9]
    assert clocks[remote, 4, sites].tolist() == [125, 125, 125]
    assert clocks[onsite, 4, sites].tolist() == [70, 50, 125]
    assert clocks[onsite, 3, sites].tolist() == [80, 60, 135]
    assert clocks[late, 4, sites].tolist() == [70, 50, 135]
    assert fallback[remote] == ()
    assert fallback[onsite] == ("serial", "overlap")
    assert fallback[late] == ("serial",)
    # At exactly D09's opening the crew can return while D01 stays held.
    ready = {0: 70, 8: 50}
    revised, _, used = limits.attended(g, ready, checks.path(g, ready), (9,), 50)
    assert not used and revised[sites].tolist() == [125, 50, 125]


def test_staffed_gate_schedules_have_enough_crews_for_every_alarm_subset():
    g = study.geometry()
    for row in rows:
        for _, jobs, sites in checks.orders_for(g, row):
            for size in range(1, len(sites) + 1):
                for flagged in combinations(sites, size):
                    clocks, fallback = limits.plan_order(g, jobs, sites, flagged)
                    for (lag, staff), rules, kept in zip(limits.SETTINGS, clocks, fallback, strict=True):
                        if staff != "onsite":
                            assert not kept
                            continue
                        report = lag + len(sites) * checks.blind.SECONDS
                        if "overlap" in kept:
                            np.testing.assert_array_equal(rules[4], rules[5])
                        if "serial" in kept:
                            np.testing.assert_array_equal(rules[3, list(jobs)], rules[2, list(jobs)])
                        for schedule in rules[3:]:
                            # An independent feasibility check. By each latest possible
                            # dispatch there must be a depot return for every job due.
                            deadlines = sorted(schedule[i] - limits.DURATION[i] for i in flagged)
                            returns = sorted(schedule[i] + limits.RETURN[i] for i in (*jobs, *flagged))
                            assert deadlines[0] >= report
                            assert all(returns[k] <= deadline for k, deadline in enumerate(deadlines))


def test_all_orders_preserve_original_jobs_and_unconstrained_results():
    g = study.geometry()
    for row in rows:
        for _, jobs, sites in checks.orders_for(g, row):
            if not sites:
                continue
            for flagged in ((), sites):
                schedules = limits.schedules(g, jobs, sites, flagged)
                np.testing.assert_array_equal(schedules[0], checks.dispatch(g, jobs, sites, flagged))
                for (lag, _), clocks in zip(limits.SETTINGS, schedules, strict=True):
                    original, together, delay, serial, revise, keep = clocks
                    report = lag + len(sites) * checks.blind.SECONDS
                    frozen = original <= report
                    np.testing.assert_array_equal(revise[frozen], original[frozen])
                    assert np.all(revise[~frozen] > report)
                    assert np.all(delay[list(jobs)] == original[list(jobs)] + report)
                    assert np.all(keep[list(jobs)] == original[list(jobs)])
                    assert np.all(together[list(jobs)] == max(together[list(jobs)]))
                    for rule in (serial, revise, keep):
                        assert set(np.flatnonzero(rule <= limits.h.HORIZON)) == set(jobs) | set(flagged)
                    if not flagged:
                        np.testing.assert_array_equal(keep, original)
                        np.testing.assert_array_equal(revise, original)
                        np.testing.assert_array_equal(serial, delay)


def test_deduplication_matches_direct_replay_after_unnecessary_assignment():
    row = next(r for r in rows if r["id"] == "126")
    g = study.geometry()
    _, jobs, sites = next(q for q in checks.orders_for(g, row) if q[0] == 8)
    clocks = limits.schedules(g, jobs, sites, (8, 9))
    saved = clocks.copy()
    storm = study.stress(lab.storm((row, row)))
    volume, depth = limits.replay(g, storm, clocks)
    np.testing.assert_array_equal(saved, clocks)
    # Original D09 is blocked and D10 is clean. Assign both crews anyway.
    # Evaluate without eliminating equivalent schedules on clean pipes.
    i = limits.SETTINGS.index((30, "reuse"))
    direct = replace(storm, release=clocks[i] + storm.at)
    pipes, streets = study.simulate(g, direct)
    np.testing.assert_allclose(volume[i], pipes.spill[storm.at + 1:].sum(axis=0), rtol=0, atol=1e-9)
    np.testing.assert_allclose(depth[i], streets.series[storm.at // study.DT:].max(axis=0) * 100,
                               rtol=0, atol=1e-9)


def test_full_bank_keeps_the_correct_control_for_each_group():
    with limits.SNAPSHOT.open(encoding="utf-8", newline="") as f:
        records = list(csv.DictReader(f))
    rules = ("delayOnly", "serial", "overlap", "addOnly", "addOnlyVsOverlap")
    groups = {"complete": 99, "elsewhere": 227, "onRoute": 79}
    keys = {(r["load"], int(r["reportLagS"]), r["crews"], r["group"], r["rule"]) for r in records}
    assert len(keys) == len(records)
    assert keys == {(load, lag, staff, group, rule) for load in checks.miss.LOADS
                    for lag, staff in limits.SETTINGS for group in groups for rule in rules}
    for row in records:
        assert int(row["trials"]) == groups[row["group"]] * checks.REPEATS
        fallback = int(row["fallbackTrials"])
        assert 0 <= fallback <= int(row["trials"])
        if row["crews"] != "onsite" or row["rule"] not in ("overlap", "serial"):
            assert fallback == 0
        if row["rule"] == "overlap" and row["reportLagS"] == "120":
            assert fallback == 0
        assert int(row["higherByOneMm"]) <= int(row["higherPeaks"]) <= int(row["trials"])
        assert int(row["lowerTotals"]) + int(row["higherTotals"]) <= int(row["trials"])
        if row["rule"] == "addOnly" and row["group"] != "onRoute":
            assert int(row["higherTotals"]) == int(row["lowerTotals"]) == 0


def test_timing_example_reverses_the_mean_peak_ranking():
    with limits.SNAPSHOT.open(encoding="utf-8", newline="") as f:
        changes = {int(r["reportLagS"]): float(r["meanDeltaMm"]) for r in csv.DictReader(f)
                   if r["rule"] == "addOnlyVsOverlap" and r["group"] == "onRoute"
                   and r["load"] == "stress" and r["crews"] == "reserve"}
    assert changes[0] > 0 and changes[60] < 0 and abs(changes[120]) < .001


def test_late_double_alarm_can_still_affect_new_jobs():
    # D04 and D05 have already opened when the report arrives. A second
    # alarm on D10 can still hold the new D09 job in the revised schedule.
    g = study.geometry()
    at = limits.SETTINGS.index((120, "reserve"))
    for flags in ((8,), (8, 9)):
        original, _, _, _, revise, keep = limits.schedules(g, (3, 4), (8, 9), flags)[at]
        np.testing.assert_array_equal(revise[[3, 4]], original[[3, 4]])
        assert keep[8] == 190
        assert revise[8] == (205 if 9 in flags else 190)
