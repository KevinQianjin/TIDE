"""Check the split network independently of the single-outlet ledger."""
from dataclasses import replace
from itertools import combinations
import json
from pathlib import Path
import sys

import numpy as np
import pytest

from harbour.flood import hydro as h
from harbour.flood.terrain import streets

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
try:
    import crew_outfalls as study
finally:
    sys.path.pop(0)

lab = study.lab
rows = list(lab.crew.other_jets(lab.timing.SOURCE.read_bytes()))


def example():
    row = next(r for r in rows if r["id"] == "55")
    return study.stress(lab.storm((row, row)))


def test_both_basins_and_pipe_tables_are_independent_of_the_live_network():
    west = {0, 1, 4, 5, 8, 9}
    east = {2, 3, 6, 7, 10, 11}
    for end, basin in ((9, west), (10, east)):
        assert {i for i in range(h.N) if end in study.downstream(i)} == basin - {end}
    assert study.downstream(9) == study.downstream(10) == []
    g = study.geometry()
    np.testing.assert_array_equal(g.routes.sum(axis=1), [1] * 9 + [0, 0, 1])
    assert g.routes[9, 10] == 0 and h.ROUTE[9, 10] == 1
    assert h.D[8] == h.D[11] == .51
    lengths, slopes = h.LENGTH.copy(), h.SLOPE.copy()
    lengths[9] = 45.
    slopes[9] = (3.16 - 2.56) / 45
    scale = np.ones(h.N)
    scale[[8, 11]] = .60 / .51
    expected = h.FULL * scale ** (8 / 3) * np.sqrt(slopes / h.SLOPE)
    np.testing.assert_allclose(g.full, expected, rtol=1e-13)
    np.testing.assert_allclose(g.maximum, h.AREA[-1] * scale**2 * lengths + h.Z[:h.N] * h.SHAFT)
    np.testing.assert_array_equal(np.flatnonzero(g.full >= lab.inflow_bound(g)), [8, 9, 10, 11])


def test_release_rules_ignore_hidden_inputs_and_only_hold_the_affected_branch():
    s = example()
    # D05 -> D09 -> D10 (targeted), D08 -> D12 -> D11 (untargeted).
    sites = [4, 8, 9, 7, 11, 3]
    base = np.full_like(s.release, len(s.rain))
    schedules = lab.crew.schedules(tuple(sites), 0)
    for k, key in enumerate(lab.crew.PLANS):
        base[k, sites] = [s.at + schedules[key][i] for i in sites]
    masked = replace(s, release=base, before=None, after=None, catchment=None,
                     rain=np.zeros_like(s.rain))
    plans = study.releases(study.geometry(), masked)
    np.testing.assert_array_equal(plans[:, sites] - s.at, [
        [100, 100, 100, 100, 100, 100],  # Together
        [65, 65, 65, 95, 90, 100],       # Capacity
        [100, 100, 65, 95, 90, 100],     # Basin
        [100, 100, 65, 100, 90, 100],    # Path
    ])
    assert (plans[:, [i for i in range(h.N) if i not in sites]] == len(s.rain)).all()


def test_stress_keeps_the_dispatch_and_targets_and_only_changes_load():
    s = lab.storm((rows[0], rows[0]))
    stress = study.stress(s)
    assert s.at == stress.at
    np.testing.assert_array_equal(s.release, stress.release)
    np.testing.assert_array_equal(stress.catchment, h.A)
    assert stress.rain[0] == 0 and np.all(stress.rain[1:481] == 180)
    assert not stress.rain[481:].any()
    np.testing.assert_array_equal(stress.before, np.where(s.before < 1, .4, 1))
    g = study.geometry()
    np.testing.assert_array_equal(study.releases(g, s), study.releases(g, stress))


def test_split_trajectory_matches_per_pipe_interpolation_and_direct_transfers():
    # Rebuild each curve from the production tables by changing physical scale.
    # No shared offset interpolation or experimental routing matrix in this reference.
    g = study.geometry()
    s = example()
    release = study.releases(g, s)[1:2]
    after = s.after.copy()
    after[8] = s.before[8]  # D09 fails.
    pipes, surface = study.simulate(g, replace(s, release=release, after=after))
    length = h.LENGTH.copy()
    length[9] = 45.
    diameter = h.D.copy()
    diameter[[8, 11]] = .60
    volumes = h.AREA * (diameter / h.D)**2 * length + h.SHAFT * h.RATIOS * diameter
    rates = h.RATING * (diameter / h.D)**(8/3)
    rates[:, 9] *= np.sqrt((.60 / 45) / h.SLOPE[9])
    maximum = volumes[-1] + h.SHAFT * (h.Z[:h.N] - diameter)
    storage = np.zeros_like(pipes.volume[:, 0])
    flow = np.zeros_like(storage)
    spill = np.zeros_like(storage)
    destinations = [4, 5, 6, 7, 8, 9, 10, 11, 9, 12, 12, 10]
    for k in range(1, len(s.rain)):
        previous = storage[k-1]
        for i in range(h.N):
            factor = after[i] if k > release[0, i] else s.before[i]
            rate = np.interp(previous[i], volumes[:, i], rates[:, i])
            flow[k, i] = min(previous[i], rate * factor)
        incoming = np.bincount(destinations, weights=flow[k])[:h.N]
        amount = previous - flow[k] + s.rain[k] * s.catchment + incoming
        storage[k] = np.minimum(amount, maximum)
        spill[k] = amount - storage[k]
    for found, ref in ((pipes.volume, storage), (pipes.flow, flow), (pipes.spill, spill)):
        np.testing.assert_allclose(found[:, 0], ref, atol=1e-11, rtol=0)
    expected = streets(replace(pipes, spill=spill[:, None]), sample=lab.DT)
    np.testing.assert_allclose(surface.series, expected.series, atol=1e-11, rtol=0)
    # A debit in one basin and equal credit in the other would pass a citywide check.
    broken = pipes.flow.copy()
    broken[300, 0, 9] += .01
    broken[300, 0, 10] -= .01
    with pytest.raises(ValueError, match="D10"):
        study.check_balance(replace(pipes, flow=broken), surface, s.catchment)
    with pytest.raises(ValueError, match="joint"):
        study.check_balance(pipes, replace(surface, shore=surface.shore + 1), s.catchment)


def test_each_failure_uses_its_own_control_and_exposes_an_interior_bottleneck():
    g = study.geometry()
    s = example()
    jobs, early, spill, peak = study.trials(g, s)
    np.testing.assert_array_equal(jobs, [0, 3, 4, 8])
    assert early.any(axis=1).tolist() == [False, True, True, True]
    for n, i in enumerate(jobs, 1):
        # Re-run each failed repair alone against its actual group clock.
        after = s.after.copy()
        after[i] = s.before[i]
        pipes, road = study.simulate(g, replace(s, release=s.release[:1], after=after))
        np.testing.assert_allclose(spill[n, 0], pipes.spill[s.at+1:, 0].sum(axis=0), atol=1e-10)
        assert peak[n, 0] == pytest.approx(100 * road.series[s.at // lab.DT:, 0].max())
    # A failed D09 repair. More water reaches D09 from D05 even though neither
    # outlet has a job. The total is effectively unchanged.
    d09 = len(jobs)  # Last single failure, before the unordered pairs.
    group, _, basin, path = spill[d09]
    assert abs(group.sum() - basin.sum()) < lab.crew.spill_map.TOTAL_TOLERANCE
    assert basin[8] - group[8] > 4 and group[4] - basin[4] > 4
    assert peak[d09, 2] - peak[d09, 0] > .6
    np.testing.assert_array_equal(path, group)
    assert peak[d09, 3] == peak[d09, 0]


def test_summaries_distinguish_jobs_from_plans_and_do_not_double_count_inlets():
    # One plan with two upstream failures and one outlet failure.
    v = np.zeros((4, len(study.PLANS), h.N))
    p = np.zeros(v.shape[:2])
    v[1, 1, :2] = lab.EVENT_M3
    v[2, 1, 3] = np.nextafter(lab.EVENT_M3, 0)
    p[1, 1] = lab.crew.PEAK_TOLERANCE
    p[2, 1] = 2 * lab.crew.PEAK_TOLERANCE
    v[3, 1, 4] = 2
    early = np.zeros((len(study.PLANS), h.N), dtype=bool)
    early[1, 1] = True
    result = study.summarize([(np.array([1, 2, 9]), early, v, p)])
    case = result["failedUpstream"]
    assert case["trials"] == 2 and case["plans"] == 1
    cap = case["capacity"]
    assert cap["plansWithRise"] == cap["higherPeaks"] == cap["higherInlets"] == 1
    assert cap["higherTotals"] == 2 and cap["worstLocalM3"] == lab.EVENT_M3
    assert result["failedOutlet"]["capacity"]["worstLocalM3"] == 2
    assert result["success"]["capacity"]["plansWithRise"] == 0


def test_snapshot_counts_distinct_plans_and_single_failures_from_service_rows(monkeypatch):
    snapshot = json.loads(study.SNAPSHOT.read_bytes())
    assert snapshot["inputs"] == study.inputs()
    targets = [set(map(int, row["targets"].split())) for row in rows]
    assert len({r["id"] for r in rows}) == len(rows)
    outlets = set(study.OUTLETS)
    counts = {"success": [1] * len(rows),
              "failedOutlet": [len(t & outlets) for t in targets],
              "failedUpstream": [len(t - outlets) for t in targets]}
    for name, jobs in counts.items():
        for cohort in ("recorded", "stress"):
            block = snapshot[cohort][name]
            assert block["plans"] == sum(n > 0 for n in jobs)
            assert block["trials"] == sum(jobs)
            for plan in study.PLANS:
                stats = block[plan]
                assert stats["plansWithRise"] <= stats["changedPlans"] <= block["plans"]
                assert stats["changedPlans"] == snapshot["recorded"][name][plan]["changedPlans"]
                if plan == "together" or name == "success" or cohort == "recorded":
                    assert stats["higherTotals"] == stats["higherPeaks"] == stats["higherInlets"] == 0
    assert snapshot["stress"]["failedOutlet"]["capacity"]["higherPeaks"] > 0
    assert snapshot["stress"]["failedUpstream"]["basin"]["higherPeaks"] > 0
    assert all(b["path"]["plansWithRise"] == 0 for b in snapshot["stress"].values())
    # Even a changed split-specific rating with the same model files is detectable.
    changed = study.geometry()
    changed.rate[1] = np.nextafter(changed.rate[1], np.inf)
    monkeypatch.setattr(study, "geometry", lambda: changed)
    assert study.inputs()["geometrySha256"] != snapshot["inputs"]["geometrySha256"]


def test_double_failures_use_the_same_timings_and_the_correct_control_across_batches():
    g = study.geometry()
    # This plan exceeds one batch and includes a repair at both outlets.
    row = next(r for r in rows if r["id"] == "87")
    s = study.stress(lab.storm((row, row)))
    jobs, early, spill, peak = study.trials(g, s)
    plans = study.releases(g, s)
    np.testing.assert_array_equal(early, plans < plans[0])
    index = 1 + len(jobs)
    pairs = list(combinations(jobs, 2))
    assert len(pairs) + index == len(spill) == len(peak)
    assert index < h.N + 1 < index + len(pairs)
    # Check releases on both sides of the chunk boundary and both failed outlets.
    for n in (index, h.N, h.N + 1, index + pairs.index((9, 10)), len(spill) - 1):
        failed = list(pairs[n-index])
        after = s.after.copy()
        after[failed] = s.before[failed]
        pipes, surface = study.simulate(g, replace(s, release=plans, after=after))
        np.testing.assert_allclose(spill[n], pipes.spill[s.at+1:].sum(axis=0), atol=1e-10, rtol=0)
        np.testing.assert_allclose(peak[n], surface.series[s.at // lab.DT:].max(axis=0) * 100, atol=1e-10)
    total = spill.sum(axis=2)
    delta = total[:, 1] - total[:, 0]
    outlet_pair = index + pairs.index((9, 10))
    west = jobs.tolist().index(9) + 1
    east = jobs.tolist().index(10) + 1
    assert delta[west] < 0 and delta[east] < 0
    assert delta[outlet_pair] > .35
    # Separate basins export independently. The combined change can flip
    # sign without any cross-basin interaction inside the pipes.
    np.testing.assert_allclose(spill[outlet_pair], spill[west] + spill[east] - spill[0], atol=1e-10)
    assert delta[outlet_pair] == pytest.approx(delta[west] + delta[east] - delta[0], abs=1e-10)


def test_pair_summary_counts_new_increases_against_both_matched_controls():
    # D05 -> D09 and D06 meet at D10. D12 drains to the other outlet.
    assert study.pair_group(4, 8) == study.pair_group(8, 4) == "inSeries"
    assert study.pair_group(4, 5) == "sameOutletBranches"
    assert study.pair_group(4, 11) == "differentOutlets"
    jobs = np.array([4, 5, 8])
    early = np.zeros((len(study.PLANS), h.N), dtype=bool)
    early[1, [4, 5]] = True
    # Rows: success, 4, 5, 8, (4, 5), (4, 8), (5, 8).
    v = np.zeros((7, len(study.PLANS), h.N))
    p = np.zeros(v.shape[:2])
    v[:, :, 8] = np.arange(7)[:, None]  # different control for every trial
    v[2, 1, 8] += .5
    v[5:, 1, 8] += .1
    p[5, 1] = .1
    p[6, 1] = .09
    case = jobs, early, v, p
    grouped = study.summarize([case], pairs=True)
    serial = grouped["inSeries"]["capacity"]
    branches = grouped["sameOutletBranches"]["capacity"]
    assert serial["higherTotals"] == serial["higherTotalOnlyAsPair"] == 1
    assert serial["higherPeakOnlyAsPair"] == serial["higherByOneMm"] == 1
    assert branches["higherTotals"] == 1 and branches["higherTotalOnlyAsPair"] == 0
    assert branches["higherPeaks"] == 1 and branches["higherByOneMm"] == 0
    assert branches["earlySuccessTrials"] == branches["plansWithRise"] == 1
    with pytest.raises(ValueError, match="Missing failure pair"):
        study.summarize([(jobs, early, v[:-1], p[:-1])], pairs=True)


def test_failed_pairs_exhaust_public_jobs_and_account_for_repeated_stress_inputs():
    data = json.loads(study.SNAPSHOT.read_bytes())["pairs"]
    west = {0, 1, 4, 5, 8, 9}
    routes = ({0, 4, 8, 9}, {1, 5, 9}, {2, 6, 10}, {3, 7, 11, 10})
    counts = {}
    for row in rows:
        targets = tuple(sorted(map(int, row["targets"].split())))
        for a, b in combinations(targets, 2):
            if (a in west) != (b in west):
                group = "differentOutlets"
            elif any({a, b} <= route for route in routes):
                group = "inSeries"
            else:
                group = "sameOutletBranches"
            counts.setdefault(group, []).append((row["id"], int(row["visits"]), targets, a, b))
    for group, records in counts.items():
        for load in ("recorded", "stress", "uniqueStress"):
            block = data[load][group]
            if load == "uniqueStress":
                assert block["plans"] == len({r[1:3] for r in records})
                assert block["trials"] == len({r[1:] for r in records})
            else:
                assert block["plans"] == len({r[0] for r in records})
                assert block["trials"] == len(records)
            for rule in study.PLANS:
                s = block[rule]
                assert s["higherByOneMm"] <= s["higherPeaks"] <= s["earlySuccessTrials"]
                assert s["higherTotalOnlyAsPair"] <= s["higherTotals"] <= s["earlySuccessTrials"]
                assert s["higherPeakOnlyAsPair"] <= s["higherPeaks"]
                if rule == "path" or load == "recorded":
                    assert s["plansWithRise"] == 0
    for load in ("stress", "uniqueStress"):
        assert sum(g["capacity"]["higherTotalOnlyAsPair"] for g in data[load].values()) == 12
