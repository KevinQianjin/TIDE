"""Checks for priority decisions made only after a simultaneous alarm report."""
from collections import Counter
import csv
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
try:
    import crew_priority as p
finally:
    sys.path.pop(0)

w = p.weather
g = w.study.geometry()
rows = list(w.tr.lab.crew.other_jets(w.tr.lab.timing.SOURCE.read_bytes()))


def test_scores_match_the_original_meter_and_ignore_unchecked_sites():
    normal = w.checks.drawdowns(g, w.study.DIAMETERS, np.ones(w.h.N))
    factors = np.ones(w.h.N)
    factors[8] = .4
    actual = w.checks.drawdowns(g, w.study.DIAMETERS, factors)
    sd = np.maximum(1., .032 * normal[:, -1:])
    rng = np.random.default_rng([w.checks.SEED, 47])
    raw = np.round(rng.normal(actual, sd, (w.checks.REPEATS, *normal.shape)), 1)
    scores = w.checks.meter_scores(g, factors, 47)
    direction = normal / sd
    expected = ((normal - raw) / sd * direction).sum(axis=-1) / np.linalg.norm(direction, axis=-1)
    np.testing.assert_allclose(scores, expected, rtol=0, atol=1e-12)
    np.testing.assert_array_equal(w.checks.measurements(g, factors, 47), expected >= 3.5)
    # Second column is just below threshold on the final reading.
    samples = np.zeros((4, w.h.N))
    samples[:, [8, 9]] = [[7, 4], [7, 4], [3.5, 3.5], [8, 3.49]]
    choices = np.array([1, 1, 0, 0])
    expected = [(0, (9, 8), 9, 0, 1), (1, (9, 8), 8, 1, 2)]
    for other in (0., 100.):
        samples[:, 10] = other
        assert list(p.reports((8, 9), samples, choices)) == expected
    assert list(p.reports((9,), samples, choices)) == []


def test_pairs_use_existing_budget_and_the_original_inspection_selection():
    counts = Counter()
    with_both = set()
    for row in rows:
        visits = tuple(map(int, row["scans"].split()))
        targets = tuple(map(int, row["targets"].split()))
        for pair, order, status in p.pair_orders(g, row):
            counts[status] += 1
            jobs = tuple(i for i in targets if i not in pair)
            if status == "budget":
                with pytest.raises(ValueError, match="Insufficient inspection budget"):
                    w.checks.choose(g, jobs, visits)
            elif status == "noCrew":
                assert not jobs
            elif status == "noChecks":
                assert not w.checks.choose(g, jobs, visits)
            else:
                assert set(jobs) == set(order.jobs)
                assert order.sites == w.checks.choose(g, jobs, visits)
                if set(pair) <= set(order.sites):
                    counts["both"] += 1
                    with_both.add(row["id"])
    assert counts == dict(noCrew=64, budget=1, noChecks=658, checked=657, both=37)
    assert len(with_both) == 23


def test_plan_47_fixed_crew_direct_legs_and_delay_boundary():
    order = w.tr.prepare(g, (0, 1, 3, 4, 6), (8, 9, 10))
    hits = (10, 8)
    leads, direct, clocks = p.dispatch(g, order, 4, hits, 8, 1)
    assert leads == (10, 8, 8, 8) and direct == [10, 8, 8, 8]
    np.testing.assert_array_equal(clocks[:, [4, 8, 10]], [[60, 170, 135]] + [[60, 115, 195]] * 3)
    for k, dest in enumerate(direct):
        assert clocks[k, dest] == clocks[k, 4] + w.tr.DIRECT[4, dest]
    for strong in (0, 2):
        alternative, _, other = p.dispatch(g, order, 4, hits, 8, strong)
        assert alternative[-1] == alternative[0]
        np.testing.assert_array_equal(other[-1], other[0])
    example = dict(clocks=clocks.tolist(), hits=hits)
    assert p.resolve(example, "signal", 59) == (0, True)
    assert p.resolve(example, "signal", 60) == (2, False)
    assert p.resolve(example, "signal", None) == (2, False)
    for invalid in (-1, True, 3.5):
        with pytest.raises(ValueError, match="delay limit"):
            p.resolve(example, "signal", invalid)
    for bad, lead in [((0, 8), 8), ((8, 8), 8), (hits, 9)]:
        with pytest.raises(ValueError, match="alarms"):
            p.dispatch(g, order, 4, bad, lead, 1)


def test_priority_keeps_original_gates_and_all_jobs_with_or_without_a_refill():
    order = w.tr.prepare(g, (0, 1, 3, 4, 6), (8, 9, 10))
    for carrier in (None, *order.jobs):
        for hits in ((10,), (9, 8), (9, 10, 8)):
            for lead in hits:
                leads, direct, clocks = p.dispatch(g, order, carrier, hits, lead, 1)
                base = w.timetable(g, order, hits, carrier, p.ACTUAL)
                np.testing.assert_array_equal(clocks[0], base)
                assert set(leads) <= set(hits)
                for k, times in enumerate(clocks):
                    np.testing.assert_array_equal(times[list(order.jobs)], base[list(order.jobs)])
                    assert set(np.flatnonzero(times <= w.h.HORIZON)) == set(hits) | set(order.jobs)
                    if carrier is None:
                        assert direct[k] == -1
                    if len(hits) == 1:
                        np.testing.assert_array_equal(times, base)


def test_public_comparisons_cover_all_settings_and_enforce_the_cap():
    with p.SNAPSHOT.open(encoding="utf-8", newline="") as f:
        records = list(csv.DictReader(f))
    expected = {(load, str(q), cohort, rule, "none" if cap is None else str(cap))
                for load in w.SCENARIOS for q in w.REMAINING for cohort in ("original", "pair")
                for rule in p.RULES[1:] for cap in p.CAPS}
    keys = [(r["load"], r["remaining"], r["cohort"], r["rule"], r["capS"]) for r in records]
    assert set(keys) == expected and len(records) == len(expected)
    full = {k[:4]: r for k, r in zip(keys, records, strict=True) if k[-1] == "none"}
    for key, r in zip(keys, records, strict=True):
        n = int(r["multi"])
        total = int(r["trials"])
        assert total == (405 if r["cohort"] == "original" else 657) * w.checks.REPEATS
        assert n == int(full[key[:4]]["multi"])
        assert 0 <= int(r["later"]) <= int(r["changed"]) <= n
        assert int(r["changed"]) + int(r["fallback"]) == int(full[key[:4]]["changed"])
        if r["capS"] != "none":
            assert int(r["maxDelayS"]) <= int(r["capS"])
        assert int(r["bothLower"]) + int(r["bothHigher"]) <= int(r["changed"])
        for unit in ("M3", "Mm"):
            scaled = float(r["multiDelta" + unit]) * n / total
            assert abs(scaled - float(r["allDelta" + unit])) <= 5.1e-10 + 5.1e-7 * n / total


def test_pair_replay_matches_independent_alarm_count_and_full_hydraulics():
    row = next(r for r in rows if r["id"] == "51")
    bank = p.run_case(row)
    orders = [order for pair, order, status in p.pair_orders(g, row)
              if status == "checked" and pair == (8, 10)]
    assert len(orders) == 1
    storms = dict(zip(w.SCENARIOS, w.storms(w.tr.lab.storm((row, row))), strict=True))
    for name in ("recorded", "west"):
        storm = storms[name]
        trials = [t for t in bank[name][0] if t["missed"] == (8, 10) and t["percent"] == 35]
        flags = w.checks.measurements(g, storm.before, 51)[:, orders[0].sites]
        assert sum(t["count"] for t in trials) == np.count_nonzero(flags.sum(axis=1) >= 2)
        case = max(trials, key=lambda t: t["count"])
        clocks = np.array(case["clocks"])
        spill, peak = w.checks.miss.replay(g, storm, clocks + storm.at)
        np.testing.assert_allclose(spill.sum(axis=1), case["volume"], rtol=0, atol=1e-9)
        np.testing.assert_allclose(peak * 10, case["peak"], rtol=0, atol=1e-9)
        if name == "west":
            assert case["strong"] == 2
            np.testing.assert_array_equal(clocks[0], clocks[p.RULES.index("single")])
