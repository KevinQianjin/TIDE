"""Offline one-refill routing. Test causality and every eligible alarm subset."""
import csv
from itertools import combinations
import math
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
try:
    import crew_loading as loading
    import crew_transfer as tr
finally:
    sys.path.pop(0)

g = tr.limits.study.geometry()
rows = list(tr.lab.crew.other_jets(tr.lab.timing.SOURCE.read_bytes()))


def test_travel_changes_only_the_origin_of_the_jet_trip():
    for i, a in enumerate(tr.XY):
        for j, b in enumerate(tr.XY):
            travel = math.dist(a, b) / 5
            assert tr.DIRECT[i, j] == 5 * math.ceil((40 + travel) / 5)
            assert tr.DIRECT[i, j] <= tr.limits.RETURN[i] + tr.limits.DURATION[j]


def test_refill_must_leave_after_the_report_and_with_its_original_crew():
    order = tr.prepare(g, (0, 8), (9,))
    assert set(order.carriers.values()) == {8}
    clocks, direct = tr.schedules(order, (9,))
    assert clocks[0, 1:, 9].tolist() == [125, 125, 105]
    assert direct[0].tolist() == [-1, 9]
    assert direct[-1].tolist() == [-1, -1]
    depot = {9: 125}
    # D09 has already opened if the report arrives at exactly 50 seconds.
    assert tr.transfer(order.gates, (9,), 49, 8, depot) == ({9: 105}, 9)
    assert tr.transfer(order.gates, (9,), 50, 8, depot) == (depot, -1)
    with pytest.raises(ValueError, match="inspection"):
        tr.prepare(g, (0, 8), (8,))
    with pytest.raises(ValueError, match="inspection"):
        tr.prepare(g, (0, 8), (-1,))
    for invalid in ((10,), (9, 9)):
        with pytest.raises(ValueError, match="alarms"):
            tr.schedules(order, invalid)


def test_forecast_and_actual_delay_are_independent():
    order = tr.prepare(g, (1, 2, 3, 8, 10), (9,))
    assert order.carriers["first"] == order.carriers["lag0"] == 8
    assert order.carriers["lag60"] == 10
    clocks, _ = tr.schedules(order, (9,))
    # A kit chosen for a late report cannot move to another crew at run time.
    assert clocks[:, -2, 9].tolist() == [105, 105, 135, 195]
    assert clocks[:, -1, 9].tolist() == [125, 125, 130, 195]
    other = tr.prepare(g, (11, 10, 5), (9,))
    assert other.carriers["first"] == 5 and other.carriers["uniform"] == 10


def test_paid_false_alarm_uses_the_single_refill_and_charges_the_return():
    # Plan 126. D10 is clear but was flagged. D05 goes straight to D10
    # and returns to the depot before it can leave for D09.
    order = tr.prepare(g, (3, 4), (8, 9))
    clocks, direct = tr.schedules(order, (9, 8))
    assert direct[0, 1] == 9
    assert clocks[0, 1, [8, 9]].tolist() == [210, 135]
    assert clocks[0, 3, [8, 9]].tolist() == [190, 115]
    assert clocks[0, 3, 8] == 115 + tr.limits.RETURN[9] + tr.limits.DURATION[8]
    for a, b in zip((clocks, direct), tr.schedules(order, (8, 9)), strict=True):
        np.testing.assert_array_equal(a, b)


def test_every_carrier_every_alarm_subset_preserves_original_gates_and_deadlines():
    for row in rows:
        for _, jobs, sites in tr.checks.orders_for(g, row):
            if not sites:
                continue
            order = tr.prepare(g, jobs, sites)
            for size in range(len(sites) + 1):
                for hits in combinations(sites, size):
                    clocks, legs = tr.schedules(order, hits)
                    for k, lag in enumerate(tr.LAGS):
                        report = lag + len(sites) * tr.checks.blind.SECONDS
                        _, depot, _ = tr.limits.attended(
                            g, tr.lab.crew.schedules(jobs, 0)["ready"], clocks[k, 0], hits, report)
                        assert np.array_equal(clocks[k, 1], depot)
                        assert np.all(clocks[k, 2:] <= depot)
                        for col, j in enumerate(order.jobs):
                            times = clocks[k, col + 2]
                            assert all(times[x] == at for x, at in order.gates.items())
                            assert set(np.flatnonzero(times <= tr.h.HORIZON)) == set(jobs) | set(hits)
                            dest = legs[k, col]
                            if dest == -1:
                                assert np.array_equal(times, depot)
                                continue
                            assert dest in hits and report < times[j]
                            assert times[dest] == times[j] + tr.DIRECT[j, dest] < depot[dest]
                            # Every other departure needs a separate return to the depot.
                            # The original carrier cannot supply a depot return at j.
                            free = sorted(times[x] + tr.limits.RETURN[x] for x in (*jobs, *hits) if x != j)
                            starts = sorted(times[x] - tr.limits.DURATION[x] for x in hits if x != dest)
                            assert all(max(report, free[n]) <= at for n, at in enumerate(starts))


def test_single_alarm_forecast_maximizes_time_saved_before_observing_any_alarm():
    for row in rows:
        for _, jobs, sites in tr.checks.orders_for(g, row):
            if not sites:
                continue
            order = tr.prepare(g, jobs, sites)
            gains = np.zeros((len(tr.LAGS), len(jobs)), dtype=int)
            for i in sites:
                clocks, _ = tr.schedules(order, (i,))
                gains += clocks[:, 1:2, i] - clocks[:, 2:, i]
            for label, values in zip(tr.POLICIES[1:], (gains.sum(axis=0), *gains), strict=True):
                j = order.carriers[label]
                assert values[order.jobs.index(j)] == max(values)
                assert j == min((site for site, v in zip(order.jobs, values) if v == max(values)),
                                key=lambda x: (order.gates[x], x))


def test_paired_metrics_match_direct_replay_without_filtering_false_alarms():
    row = next(r for r in rows if r["id"] == "126")
    trial = next(t for t in tr.run_case(row)["stress"] if t.missed == 8 and t.flagged == (8, 9))
    storm = tr.limits.study.stress(tr.lab.storm((row, row)))
    volume, peak = tr.checks.miss.replay(g, storm, trial.clocks + storm.at)
    np.testing.assert_allclose(trial.spill, volume, rtol=0, atol=1e-9)
    np.testing.assert_allclose(trial.peak, peak, rtol=0, atol=1e-9)
    assert trial.spill[0, 3].sum() < trial.spill[0, 1].sum()


def test_snapshot_contains_all_delays_groups_and_forecasts():
    with tr.SNAPSHOT.open(encoding="utf-8", newline="") as f:
        records = list(csv.DictReader(f))
    totals = {"complete": 99, "elsewhere": 227, "onRoute": 79, "all": 405}
    keys = {(r["load"], r["group"], int(r["lagS"]), r["carrier"]) for r in records}
    assert len(keys) == len(records)
    assert keys == {(load, group, lag, carrier) for load in tr.checks.miss.LOADS
                    for group in totals for lag in tr.LAGS for carrier in tr.POLICIES}
    for r in records:
        n = int(r["trials"])
        assert n == totals[r["group"]] * tr.checks.REPEATS
        assert int(r["higherTotals"]) + int(r["lowerTotals"]) <= int(r["fasterTrials"]) <= n
        if r["lagS"] == "120":
            assert int(r["fasterTrials"]) == 0
        if r["group"] in ("complete", "elsewhere"):
            assert float(r["meanDeltaM3"]) == float(r["meanDeltaMm"]) == 0


def test_loading_cost_applies_without_an_alarm_and_never_switches_carriers():
    order = tr.prepare(g, (0, 5, 10, 11), (9,))
    assert order.carriers["first"] == 5
    # A late D06 holds dependent gates. D11 now opens first, but the
    # preassigned refill still leaves from D06 even when D10 is flagged.
    jobs = list(order.jobs)
    assert loading.schedule(g, order, (), None)[jobs].tolist() == [90, 65, 75, 90]
    assert loading.schedule(g, order, (), 30)[jobs].tolist() == [95, 95, 75, 95]
    result = loading.schedule(g, order, (9,), 30)
    assert result[9] == result[5] + tr.DIRECT[5, 9] == 150
    with pytest.raises(ValueError, match="Loading time"):
        loading.schedule(g, order, (), -5)
    with pytest.raises(ValueError, match="Unexpected alarm"):
        loading.schedule(g, order, (8,), 5)


def test_free_loading_reproduces_depot_and_first_gate_across_all_subsets():
    for row in rows:
        for _, jobs, sites in tr.checks.orders_for(g, row):
            if not sites:
                continue
            order = tr.prepare(g, jobs, sites)
            col = 2 + order.jobs.index(order.carriers["first"])
            for size in range(len(sites) + 1):
                for hits in combinations(sites, size):
                    clocks, _ = tr.schedules(order, hits)
                    for cost, j in ((None, 1), (0, col)):
                        assert np.array_equal(loading.schedule(g, order, hits, cost), clocks[0, j])


def test_loading_comparison_counts_every_order_including_unused_refills():
    with loading.SNAPSHOT.open(encoding="utf-8", newline="") as f:
        records = list(csv.DictReader(f))
    for delay in loading.PENALTIES:
        rows_at_delay = [r for r in records if int(r["loadingS"]) == delay]
        assert len(rows_at_delay) == 4
        combined = next(r for r in rows_at_delay if r["group"] == "all")
        groups = [r for r in rows_at_delay if r is not combined]
        for key in ("trials", "higherTotals", "higherPeaks", "orders", "packedOrders",
                    "fasterTrials", "selectiveHigherTotals", "selectiveHigherPeaks"):
            assert int(combined[key]) == sum(int(r[key]) for r in groups)
        for key in ("meanDeltaM3", "meanDeltaMm", "selectiveDeltaM3", "selectiveDeltaMm"):
            mean = sum(float(r[key]) * int(r["trials"]) for r in groups) / int(combined["trials"])
            assert abs(float(combined[key]) - mean) < 1e-6
        assert int(combined["fasterTrials"]) <= int(combined["packedOrders"]) * tr.checks.REPEATS
        if delay == 0:
            assert combined["packedOrders"] == combined["orders"]
            assert combined["selectiveDeltaM3"] == combined["meanDeltaM3"]
            assert combined["selectiveDeltaMm"] == combined["meanDeltaMm"]


def test_scheduled_wait_can_absorb_loading_before_the_crew_leaves():
    # Plan 191 with a D11 inspection. D06 is ready at 65 s but held to 90 s.
    order = tr.prepare(g, (0, 1, 2, 4, 5, 6, 9, 11), (10,))
    assert order.carriers["first"] == 9
    assert tr.select_carrier(g, order, 25) == 5
    assert tr.select_carrier(g, order, 30) is None
    assert tr.select_carrier(g, tr.prepare(g, (0, 8), (9,)), 5) is None
    depot = loading.schedule(g, order, (10,), None)
    direct = loading.schedule(g, order, (10,), 25, carrier=5)
    assert direct[10] == 150 and depot[10] == 165
    assert direct[5] == depot[5] == 90
    with pytest.raises(ValueError, match="Loading time"):
        tr.select_carrier(g, order, -5)


def test_selective_assignment_uses_only_prior_waits_and_keeps_every_deadline():
    for row in rows:
        for _, jobs, sites in tr.checks.orders_for(g, row):
            if not sites:
                continue
            order = tr.prepare(g, jobs, sites)
            carriers = [tr.select_carrier(g, order, p) for p in loading.PENALTIES]
            # Independent enumeration over single alarms. Maximize seconds
            # saved among crews that can still meet the entire original order.
            ready = tr.lab.crew.schedules(jobs, 0)["ready"]
            gains = np.zeros(len(order.jobs), dtype=int)
            for i in sites:
                clocks, _ = tr.schedules(order, (i,))
                gains += clocks[0, 1, i] - clocks[0, 2:, i]
            for delay, selected in zip(loading.PENALTIES, carriers, strict=True):
                feasible = []
                for j, gain in zip(order.jobs, gains, strict=True):
                    actual = tr.checks.path(g, ready | {j: ready[j] + delay})
                    if gain and all(actual[i] == order.gates[i] for i in jobs):
                        feasible.append((-gain, order.gates[j], j))
                assert selected == (min(feasible)[2] if feasible else None)
            for size in range(len(sites) + 1):
                for hits in combinations(sites, size):
                    paired = loading.paired(g, order, hits, carriers)
                    clocks, _ = tr.schedules(order, hits)
                    for j, actual in zip(carriers, paired[-len(carriers):], strict=True):
                        col = 1 if j is None else 2 + order.jobs.index(j)
                        np.testing.assert_array_equal(actual, clocks[0, col])
                        assert np.all(actual <= paired[0])
                        if not hits:
                            np.testing.assert_array_equal(actual, paired[0])
