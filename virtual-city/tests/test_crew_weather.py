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
    expected = w.assignments(g, order, signals)
    assert np.all(expected[0, 3:] == 0)
    np.testing.assert_array_equal(expected[:, 3::2], expected[:, 4::2])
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
    order = w.tr.prepare(g, (0, 5, 10, 11), (9,))
    s = dict(zip(w.SCENARIOS, w.storms(w.tr.lab.storm((row, row))), strict=True))["west"]
    release = np.stack([w.timetable(g, order, case["hits"], j) for j in case["carriers"]]) + s.at
    spill, peak = w.checks.miss.replay(g, s, release)
    np.testing.assert_allclose(spill.sum(axis=1), case["volume"], atol=1e-9, rtol=0)
    np.testing.assert_allclose(peak * 10, case["peak"], atol=1e-9, rtol=0)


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
