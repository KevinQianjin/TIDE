"""Independent checks for paired alarm-priority validation."""
from collections import Counter
import csv
from itertools import combinations, product
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
try:
    import priority_holdout as study
finally:
    sys.path.pop(0)

w = study.weather
g = w.study.geometry()
source = list(study.lab.crew.other_jets(study.lab.timing.SOURCE.read_bytes()))


@pytest.fixture(scope="module")
def cases():
    return study.sample(g, source)


def test_disjoint_balanced_sample_uses_only_affordable_inspections(cases):
    assert cases == study.sample(g, source[::-1])
    targets = {frozenset(map(int, r["targets"].split())) for r in source}
    prior_orders = {t.difference(drop) for t in targets for n in range(3) for drop in combinations(t, n)}
    counts = Counter(pair for _, _, pair, _ in cases)
    assert counts == {pair: 12 for pair in combinations(range(8, 12), 2)}
    reserved = set()
    blind = w.checks.blind
    for i, (key, jobs, pair, sites) in enumerate(cases):
        assert i == key and frozenset(jobs) not in prior_orders
        assert sites == w.checks.choose(g, jobs, jobs)
        visits = len(jobs) + len(sites)
        assert (visits + 1) * blind.SECONDS <= blind.LIMIT
        assert blind.FIXED + visits * blind.COST <= blind.CREDITS
        assert set(pair) <= set(sites) and not set(jobs) & set(sites)
        for extra in ((), pair[:1], pair[1:], pair):
            mask = frozenset(jobs + extra)
            assert mask not in targets | reserved
            reserved.add(mask)
    assert len(reserved) == 288
    assert study.FIRST_KEY > max(int(r["id"]) for r in source)
    assert study.STREAMS == 4 and w.checks.REPEATS == 4096


def test_roles_are_reversed_with_no_duplicate_equal_pair(cases):
    _, jobs, pair, _ = cases[0]
    variants = list(study.variants(jobs, pair))
    assert len(variants) == 7
    losses = [(loss, *np.rint(100 * (1 - b[list(pair)])).astype(int)) for loss, b in variants]
    assert losses == [(0, 60, 0), (0, 0, 60), (15, 60, 15), (15, 15, 60),
                      (20, 60, 20), (20, 20, 60), (60, 60, 60)]
    for loss, before in variants:
        np.testing.assert_array_equal(before[list(jobs)], .4)
        np.testing.assert_array_equal(before[list(set(range(w.h.N)) - set(jobs + pair))], 1.)
    assert study.priority.STRONG == 7 and w.checks.THRESHOLD == 3.5
    for centre in (9, 10, w.h.CLEAR):
        storm = study.storm_for(jobs, centre, variants[0][1])
        assert storm.at == w.h.START + (1 + len(jobs)) * w.checks.blind.SECONDS
        pulse = w.h.Pulse(180, centre)
        np.testing.assert_array_equal(storm.rain, w.h.rain_line(pulse, storm.at + w.h.HORIZON))
        np.testing.assert_array_equal(storm.catchment, w.h.A * pulse.weights())
        np.testing.assert_array_equal(storm.after, 1.)


def test_combined_reports_match_individual_meter_and_carrier_draws(cases):
    _, jobs, pair, sites = cases[0]
    order = w.tr.prepare(g, jobs, sites)
    before = list(study.variants(jobs, pair))[2][1]
    storm = study.storm_for(jobs, 9, before)
    meters, forecasts = [], []
    expected = Counter()
    for stream in range(study.STREAMS):
        key = study.FIRST_KEY + stream
        scores = w.checks.meter_scores(g, before, key)
        meters.append(scores)
        picks = study.forecast_choices(g, order, storm, key)
        forecasts.append(picks)
        assert picks.shape == (4096, 3)
        for row, choices in zip(scores, picks, strict=True):
            hits = tuple(sorted((i for i in sites if row[i] >= 3.5), key=study.priority.outfall_key))
            if len(hits) < 2:
                continue
            top = max(hits, key=row.__getitem__)
            strong = sum(row[i] >= 7 for i in hits)
            for k, j in enumerate(choices):
                expected[(j, hits, top, strong), k, stream] += 1
    assert all(not np.array_equal(a, b) for a, b in combinations(meters, 2))
    actual = study.grouped(sites, meters, forecasts)
    assert {(r, k, s): n for r, a in actual.items()
            for (k, s), n in np.ndenumerate(a) if n} == expected


def test_replay_keeps_noise_paired_and_matches_independent_hydraulics(cases, monkeypatch):
    index, jobs, pair, sites = cases[0]
    keys = []
    original = w.checks.meter_scores

    def measured(g, before, key):
        keys.append(key)
        return original(g, before, key)

    monkeypatch.setattr(w.checks, "meter_scores", measured)
    results = study.run_case(cases[0])
    assert keys == list(range(100000, 100004)) * 7
    assert len(results) == 21
    for groups in zip(*[iter(results)] * 3, strict=True):
        # Forecast choices differ with the storm. Alarms must still match.
        counts = [sum((np.array(t["weights"]) for t in group), np.zeros((3, 4)))
                  for _, _, group in groups]
        for count in counts:
            np.testing.assert_array_equal(count, np.tile(counts[0][0], (3, 1)))
    before = list(study.variants(jobs, pair))[2][1]
    storm = study.storm_for(jobs, 9, before)
    load, loss, trials = results[6]
    assert (load, loss) == ("west", 15)
    trial = max(trials, key=lambda t: np.sum(t["weights"]))
    clocks = np.array(trial["clocks"])
    spill, peak = w.checks.miss.replay(g, storm, clocks + storm.at)
    np.testing.assert_allclose(spill.sum(axis=1), trial["volume"], rtol=0, atol=1e-9)
    np.testing.assert_allclose(peak * 10, trial["peak"], rtol=0, atol=1e-9)


def test_empty_reports_count_and_overlapping_harm_is_counted_once(monkeypatch):
    monkeypatch.setattr(study, "LOADS", {"west": 9})
    monkeypatch.setattr(study, "LOSSES", (15,))
    # One paired trial worsens both outcomes. Another raises only peak.
    def trial(weights, spill):
        return dict(hits=(0, 1), clocks=[[0, 20]] + [[16, 10]] * 3,
                    volume=[1, spill, spill, spill], peak=[1, 2, 2, 2],
                    weights=[weights, [1, 1, 1, 1], [1, 1, 1, 1]])

    trials = [trial([1, 2, 3, 4], 2), trial([0, 0, 0, 2], 1)]
    rows = study.report([("west", 15, trials), ("west", 15, [])])
    caps = {r["capS"]: r for r in rows if r["rule"] == "single" and r["remaining"] == 35}
    assert caps[15]["fallback"] == 12 and caps[15]["eitherHigher"] == 0
    r = caps[30]
    assert r["trials"] == 2 * 4096 * 4
    assert r["multi"] == r["changed"] == r["eitherHigher"] == 12
    assert r["moreSpill"] == r["bothHigher"] == 10
    assert (r["minPerStream"], r["maxPerStream"]) == (1, 6)
    assert r["allDeltaM3"] == round(10 / r["trials"], 9)
    assert r["multiDeltaMm"] == 1


def test_moderate_outlets_can_increase_spill_in_every_noise_stream(cases, monkeypatch):
    """Post-hoc check using the two actual outlet losses from the earlier plan 39."""
    outlets = [case for case in cases if case[2] == (9, 10)]
    assert len(outlets) == 12
    original = next(r for r in source if r["id"] == "39")
    before = w.tr.lab.storm((original, original)).before
    losses = tuple(int(round(100 * (1 - before[i]))) for i in (9, 10))
    assert losses == (33, 27)

    def moderate(jobs, pair):
        for left, right in (losses, losses[::-1]):
            factors = np.ones(w.h.N)
            factors[list(jobs)] = .70
            factors[list(pair)] = 1 - np.array([left, right]) / 100
            yield right, factors

    monkeypatch.setattr(study, "variants", moderate)
    monkeypatch.setattr(study, "FIRST_KEY", 200000)
    monkeypatch.setattr(study, "LOADS", {"uniform": w.h.CLEAR})
    monkeypatch.setattr(study, "LOSSES", (27, 33))
    results = [result for case in outlets for result in study.run_case(case)]
    rows = {r["loss"]: r for r in study.report(results)
            if r["rule"] == "single" and r["remaining"] == 35 and r["capS"] == "none"}
    for loss, changes, harms, lo, hi, delta in (
        (27, 71, 71, 13, 24, .001596672),
        (33, 19442, 6549, 1616, 1674, .089449853),
    ):
        r = rows[loss]
        assert r["trials"] == r["multi"] == 196608
        assert r["changed"] == changes and r["moreSpill"] == r["eitherHigher"] == harms
        assert (r["minPerStream"], r["maxPerStream"]) == (lo, hi)
        assert r["lessSpill"] == r["lowerPeak"] == r["higherPeak"] == 0
        assert r["allDeltaM3"] == delta and r["maxDelayS"] == 75


def test_preview_reads_exact_aggregates_and_rejects_duplicate_settings(tmp_path, monkeypatch):
    rows = study.published()
    assert study.priority.render_csv(rows) == study.SNAPSHOT.read_text(encoding="utf-8")
    assert "__HOLDOUT_DATA__" not in study.demo_html(rows)
    invalid = tmp_path / "duplicate.csv"
    invalid.write_text(study.priority.render_csv([*rows[1:], rows[1]]), encoding="utf-8")
    monkeypatch.setattr(study, "SNAPSHOT", invalid)
    with pytest.raises(ValueError, match="missing or duplicated"):
        study.published()


def test_all_settings_use_paired_denominators_and_preserve_delay_caps():
    with study.SNAPSHOT.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    expected = set(product(study.LOADS, map(str, study.LOSSES), map(str, w.REMAINING),
                           study.priority.RULES[1:], ("0", "15", "30", "45", "60", "none")))
    keyed = {(r["load"], r["loss"], r["remaining"], r["rule"], r["capS"]): r for r in rows}
    assert len(rows) == len(expected) and set(keyed) == expected
    for (load, loss, percent, rule, cap), r in keyed.items():
        n = int(r["multi"])
        total = int(r["trials"])
        assert int(r["scenarios"]) == (72 if loss == "60" else 144)
        assert total == int(r["scenarios"]) * 4 * 4096
        assert n == int(keyed["west", loss, "35", "single", "none"]["multi"])
        assert 0 < n <= total
        changed = int(r["changed"])
        assert changed + int(r["fallback"]) == int(keyed[load, loss, percent, rule, "none"]["changed"])
        if cap != "none":
            assert int(r["maxDelayS"]) <= int(cap)
        worse = int(r["eitherHigher"])
        assert worse == int(r["moreSpill"]) + int(r["higherPeak"]) - int(r["bothHigher"])
        assert 0 <= int(r["minPerStream"]) <= worse / 4 <= int(r["maxPerStream"]) <= total / 4
        assert worse + int(r["bothLower"]) <= changed <= n
        for unit in ("M3", "Mm"):
            scaled = float(r["multiDelta" + unit]) * n / total
            assert abs(scaled - float(r["allDelta" + unit])) <= 5.1e-10 + 5.1e-7 * n / total
