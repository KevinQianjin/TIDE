"""Independent checks of the weather replay and its observation boundary."""
import csv
from pathlib import Path
import sys

import numpy as np
import pytest

from harbour.flood.rainfall import RainEstimate

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
try:
    import crew_weather as w
finally:
    sys.path.pop(0)

g = w.study.geometry()
rows = list(w.tr.lab.crew.other_jets(w.tr.lab.timing.SOURCE.read_bytes()))


def test_gauges_use_observation_times_and_match_rain_estimator():
    s = w.tr.lab.storm((rows[0], rows[0]))
    altered = s.rain.copy()
    altered[w.h.START + 1:] = 0
    obs = w.observations(s.rain, s.catchment, 0)
    np.testing.assert_array_equal(w.observations(altered, s.catchment, 0), obs)
    assert max(w.WEATHER_AT) <= w.h.START <= s.at
    assert obs.shape == (w.checks.REPEATS, 3, 12)
    assert not np.array_equal(w.observations(s.rain, s.catchment, 1), obs)
    obs[:3] = np.array([1.9, 2., 187.])[:, None, None]
    expected = [RainEstimate.estimate(draw).rates for draw in obs]
    np.testing.assert_array_equal(w.estimate(obs), expected)
    for invalid in (obs[:, :2], obs[:, :, :-1], obs - 200, obs * np.nan):
        with pytest.raises(ValueError, match="rain readings"):
            w.estimate(invalid)


def test_city_average_preserves_catchment_input_and_removes_location():
    rates = np.full(w.h.N, 80.)
    alternate = rates.copy()
    alternate[9] += 40
    alternate[10] -= 40 * w.h.A[9] / w.h.A[10]
    readings = np.repeat(np.array([rates, alternate])[:, None, :], 3, axis=1)
    signals = w.forecasts(g, w.estimate(readings))
    for city, local in zip(signals[::2], signals[1::2], strict=True):
        np.testing.assert_allclose(city[0], city[1], atol=1e-12, rtol=0)
        np.testing.assert_allclose(city[0], local[0], atol=1e-12, rtol=0)
    assert not np.allclose(signals[3][0], signals[3][1])


def test_flow_routes_supply_only_downstream_and_caps_the_extra_service():
    rates = np.array([np.linspace(0, 180, w.h.N), np.full(w.h.N, 180.), np.zeros(w.h.N)])
    result = w.pressure(g, w.inflow(g, rates), 50)
    for draw, row in enumerate(rates):
        def incoming(site):
            upstream = np.flatnonzero(w.study.LINKS == site)
            return row[site] * w.h.A[site] + sum(min(g.full[i], incoming(i)) for i in upstream)
        expected = [max(0., min(incoming(i), g.full[i]) - g.full[i] / 2) for i in range(w.h.N)]
        np.testing.assert_allclose(result[draw], expected, atol=1e-12, rtol=0)


def test_carriers_chosen_before_alarms_and_dry_ties_skip_the_refill():
    order = w.tr.prepare(g, (0, 5, 10, 11), (9,))
    weather = np.zeros((2, 3, w.h.N))
    weather[1] = 180
    signals = w.forecasts(g, w.estimate(weather))
    plans = {t: w.assignments(g, order, signals, t) for t in w.TIMES}
    for picks in plans.values():
        assert np.all(picks[0, 3:] == 0)
        np.testing.assert_array_equal(picks[:, 3::2], picks[:, 4::2])
    expected = np.column_stack([plans[t] for t, _ in w.SETTINGS])
    candidates = w.options(order)
    for hit in (True, False):
        # With every alarm inverted, the same crews still departed.
        readings = np.full((len(weather), w.h.N), hit)
        actual = list(w.decisions(g, order, signals, readings))
        assert all(hits == ((9,) if hit else ()) for _, hits, _ in actual)
        assert sorted((tuple(candidates.index(j) for j in picks), n) for picks, _, n in actual) == \
            sorted((tuple(row), 1) for row in expected)


def test_planning_scores_count_loading_on_quiet_orders_and_every_single_alarm():
    # Include high-cardinality check routes and held gates.
    for row in rows:
        for _, jobs, sites in w.checks.orders_for(g, row):
            if not sites:
                continue
            order = w.tr.prepare(g, jobs, sites)
            gains = w.alternatives(g, order)
            np.testing.assert_array_equal(gains[0], np.zeros(w.h.N))
            for j, source in enumerate(w.options(order)[1:], 1):
                total = np.zeros(w.h.N)
                for alarm in [(), *((i,) for i in sites)]:
                    base = w.loading.schedule(g, order, alarm, None)
                    loaded = w.loading.schedule(g, order, alarm, w.PENALTY, carrier=source)
                    assert set(np.flatnonzero(loaded <= w.h.HORIZON)) == set(jobs) | set(alarm)
                    total += base - loaded
                np.testing.assert_array_equal(gains[j], total / (len(sites) + 1))


def test_faster_replay_charges_actual_seconds_and_recomputes_each_quiet_schedule():
    order = w.tr.prepare(g, (0, 5, 10, 11), (9,))
    original = w.loading.schedule(g, order, (), None)
    for carrier in order.jobs:
        chosen = [carrier] * (len(w.SETTINGS) * len(w.POLICIES))
        clocks = w.dispatches(g, order, (), chosen)
        for setting in w.SETTINGS:
            expected = w.loading.schedule(g, order, (), setting[1], carrier=carrier)
            np.testing.assert_array_equal(clocks[w.column("first", setting)], expected)
            if setting[1] == 0:
                np.testing.assert_array_equal(expected, original)
        with pytest.raises(ValueError):
            w.dispatches(g, order, (), chosen[:-1])
    # A faster physical loading time does not imply a revised forecast.
    for seconds in w.TIMES:
        gains = w.alternatives(g, order, seconds)
        for k, carrier in enumerate(w.options(order)[1:], 1):
            differences = [w.loading.schedule(g, order, alarm, None)
                           - w.loading.schedule(g, order, alarm, seconds, carrier=carrier)
                           for alarm in ((), (9,))]
            np.testing.assert_array_equal(gains[k], np.mean(differences, axis=0))


def test_local_and_average_use_same_alarms_and_hold_out_hidden_loss():
    row = next(r for r in rows if r["id"] == "251")
    runs = {name: trials for name, (trials, _) in w.run_case(row).items()}
    w.verify_pairs(runs)
    for a, b in (("recorded", "lossOnly"), ("rainOnly", "stress")):
        assert sum(t["count"] for t in runs[a]) == sum(t["count"] for t in runs[b])
    tampered = dict(runs, recorded=[dict(t, carriers=()) for t in runs["recorded"]])
    with pytest.raises(ValueError, match="Hidden loss"):
        w.verify_pairs(tampered)
    # Direct hydraulic replay of the most common outcome, including
    # the complete pipe history, without the repeated-schedule shortcut.
    case = max((r for r in runs["west"] if r["missed"] == 9), key=lambda r: r["count"])
    # At half capacity the faster plan switches from D11 to D06. Merely
    # executing the old assignment faster must not trigger that switch.
    assert [case["carriers"][w.column("local50", s)] for s in w.SETTINGS] == [10, 10, 5, 10, 5]
    order = w.tr.prepare(g, (0, 5, 10, 11), (9,))
    s = dict(zip(w.SCENARIOS, w.storms(w.tr.lab.storm((row, row))), strict=True))["west"]
    schedules = []
    for setting in w.SETTINGS:
        planned, actual = setting
        for rule in w.POLICIES:
            j = case["carriers"][w.column(rule, setting)]
            if planned == w.PENALTY:
                assert j == case["carriers"][w.POLICIES.index(rule)]
            schedules.append(w.loading.schedule(g, order, case["hits"],
                                                None if j is None else actual, carrier=j))
    release = np.stack(schedules) + s.at
    # Both crews need 15 s travel and 40 s setup. The earlier opening
    # of D06 is what makes the direct repair of D10 finish sooner.
    for setting, carrier, departure, finish in [((10, 5), 10, 80, 135), ((5, 5), 5, 70, 125)]:
        schedule = release[w.column("local50", setting)] - s.at
        assert w.tr.TRAVEL[carrier, 9] == 15 and w.tr.SETUP[9] == 40
        assert schedule[carrier] == departure and schedule[9] == finish
    spill, peak = w.checks.miss.replay(g, s, release)
    np.testing.assert_allclose(spill.sum(axis=1), case["volume"], atol=1e-9, rtol=0)
    np.testing.assert_allclose(peak * 10, case["peak"], atol=1e-9, rtol=0)


def test_west_reversal_is_caused_by_opening_d05_while_d09_is_blocked():
    row = next(r for r in rows if r["id"] == "47")
    order = next(w.tr.prepare(g, jobs, sites) for m, jobs, sites in w.checks.orders_for(g, row) if m == 8)
    storm = dict(zip(w.SCENARIOS, w.storms(w.tr.lab.storm((row, row))), strict=True))["west"]
    assert w.study.LINKS[4] == 8 and storm.before[8] < 1 and storm.before[10] == 1
    readings = w.checks.measurements(g, storm.before, 47)
    signals = w.forecasts(g, w.estimate(w.observations(storm.rain, storm.catchment, 47)))
    cases = [(picks, n) for picks, hits, n in w.decisions(g, order, signals, readings) if hits == (8, 10)]
    assert sum(n for picks, n in cases if picks[w.column("local35", (10, 10))] == 4) == 2
    slow, fast = (w.timetable(g, order, (8, 10), 4, t) for t in (10, 5))
    assert (slow[4], fast[4], slow[8], fast[8]) == (65, 60, 170, 170)
    np.testing.assert_array_equal(np.flatnonzero(slow != fast), (4, 10))
    # Hydraulic counterfactuals isolate the two changes, independent of
    # whether the crew could perform the hybrid schedule.
    only_d05, only_d11 = slow.copy(), slow.copy()
    only_d05[4], only_d11[10] = fast[4], fast[10]
    release = np.stack((slow, fast, only_d05, only_d11)) + storm.at
    spill, peak = w.checks.miss.replay(g, storm, release)
    for values in (spill, peak):
        np.testing.assert_allclose(values[[0, 1]], values[[3, 2]], atol=1e-10, rtol=0)
    assert spill[1, 4] < spill[0, 4] and spill[1, 8] > spill[0, 8]
    assert spill[1].sum() > spill[0].sum() and peak[1] > peak[0]


def test_fixed_plan_and_replanning_effects_are_paired_before_averaging():
    # Same summary means do not imply the same draws improved.
    trials = []
    for plan, pairs in enumerate((((1., 2.), (3., 4.)), ((4., 5.), (2., 3.)))):
        n = len(w.SETTINGS) * len(w.POLICIES)
        row = dict(plan=plan, count=16, carriers=[5] * n, volume=[0.] * n, peak=[0.] * n)
        for setting, (spill, peak) in zip(((10, 5), (5, 5)), pairs, strict=True):
            j = w.column("local50", setting)
            row["volume"][j], row["peak"][j] = spill, peak
            row["carriers"][j] = setting[0]
        trials.append(row)
    stats = w.compare(trials, "local50", "local50", (5, 5), (10, 5))
    assert stats["trials"] == 32
    assert stats["meanDeltaM3"] == stats["meanDeltaMm"] == 0
    assert stats["bothLower"] == stats["bothHigher"] == 16
    assert stats["differentCrew"] == stats["trials"]


def test_plan_sensitivity_removes_all_variants_and_draws_of_each_plan_together():
    # Two distinct orders from plan 7. The first order has two sensor outcomes.
    ids = [7, 7, 7, 11, 19]
    weights = np.array([3, 1, 4, 4, 4])
    volume = np.array([0., 8., 6., 1., -2.])
    depth = np.array([4., 0., -1., 3., 2.])
    stats = w.plan_sensitivity(ids, weights, volume, depth)
    assert stats["plans"] == 3
    for unit, per_order in (("M3", [2., 6., 1., -2.]), ("Mm", [3., -1., 3., 2.])):
        a, b, c, d = per_order
        omitted = [(c + d) / 2, (a + b + d) / 3, (a + b + c) / 3]
        assert stats["equalPlan" + unit] == round(((a + b) / 2 + c + d) / 3, 6)
        assert stats["omitMin" + unit] == round(min(omitted), 6)
        assert stats["omitMax" + unit] == round(max(omitted), 6)
    with pytest.raises(ValueError, match="multiple plans"):
        w.plan_sensitivity([7] * len(ids), weights, volume, depth)


def test_weather_snapshot_has_all_controls_and_complete_groups():
    with w.SNAPSHOT.open(encoding="utf-8", newline="") as f:
        records = list(csv.DictReader(f))
    comparisons = {(p, "depot") for p in w.POLICIES[1:]}
    comparisons.update((f"local{p}", f"mean{p}") for p in w.REMAINING)
    index = {(r["load"], r["group"], r["policy"], r["baseline"]): r for r in records}
    groups = {"all": 405, "onRoute": 79, "complete": 99, "elsewhere": 227}
    assert len(records) == len(index)
    assert set(index) == {(load, group, p, b) for load in w.SCENARIOS for group in groups
                          for p, b in comparisons}
    for (load, group, policy, baseline), r in index.items():
        n = int(r["trials"])
        assert n == groups[group] * w.checks.REPEATS
        assert 1 < int(r["plans"]) <= groups[group]
        for unit in ("M3", "Mm"):
            assert float(r["omitMin" + unit]) <= float(r["meanDelta" + unit]) <= float(r["omitMax" + unit])
        for metric in ("Totals", "Peaks"):
            assert int(r["higher" + metric]) + int(r["lower" + metric]) <= int(r["differentCrew"]) <= n
        if baseline != "depot":
            for metric in ("meanDeltaM3", "meanDeltaMm"):
                delta = float(index[load, group, policy, "depot"][metric]) - float(index[load, group, baseline, "depot"][metric])
                assert abs(delta - float(r[metric])) < 2e-6
        if group == "all":
            for metric in ("trials", "loaded", "differentCrew", "higherTotals", "bothLower", "bothHigher"):
                assert int(r[metric]) == sum(int(index[load, g, policy, baseline][metric])
                                             for g in groups if g != "all")


def test_speed_snapshot_decomposes_timing_and_reassignment_in_each_group():
    with w.SNAPSHOT.open(encoding="utf-8", newline="") as f:
        original = {(r["load"], r["group"], r["policy"]): r for r in csv.DictReader(f)
                    if r["policy"].startswith("local") and r["baseline"] == "depot"}
    with w.SPEED_SNAPSHOT.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    index = {(r["load"], r["group"], r["policy"], int(r["plannedS"]), int(r["actualS"]),
              r["baseline"]): r for r in rows}
    assert len(rows) == len(index) == len(original) * 14
    for key, base in original.items():
        for seconds in (0, 5):
            def result(planned, baseline):
                return index[*key, planned, seconds, baseline]
            fixed = result(10, "depot")
            adapted = result(seconds, "depot")
            change = result(seconds, "fixed")
            assert fixed["loaded"] == base["loaded"]
            assert int(result(10, "original")["differentCrew"]) == 0
            assert change["differentCrew"] == result(seconds, "original")["differentCrew"]
            for metric in ("meanDeltaM3", "meanDeltaMm"):
                for planned, row in ((10, fixed), (seconds, adapted)):
                    delta = float(row[metric]) - float(base[metric])
                    assert abs(delta - float(result(planned, "original")[metric])) < 2e-6
                    assert result(planned, "average")["trials"] == base["trials"]
                delta = float(adapted[metric]) - float(fixed[metric])
                assert abs(delta - float(change[metric])) < 2e-6
    for r in rows:
        n = int(r["trials"])
        assert int(r["bothLower"]) + int(r["bothHigher"]) <= n
        if r["baseline"] in ("fixed", "average", "depot"):
            assert int(r["higherTotals"]) + int(r["lowerTotals"]) <= int(r["differentCrew"]) <= n
