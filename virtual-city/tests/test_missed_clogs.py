"""Independent checks for incomplete work orders and incorrect clearance records."""
from dataclasses import replace
import json
from pathlib import Path
import sys

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
try:
    import missed_clogs as miss
finally:
    sys.path.pop(0)

study = miss.study
lab = study.lab
rows = list(lab.crew.other_jets(lab.timing.SOURCE.read_bytes()))


def test_incomplete_and_inconsistent_orders():
    g = study.geometry()
    with pytest.raises(ValueError, match="previously visited"):
        miss.omit(g, 0, (2, 9), {2}, 9)
    with pytest.raises(ValueError, match="needs a visit"):
        miss.omit(g, 0, (2, 9), {9}, 9)
    assert miss.run_case(next(r for r in rows if len(r["targets"].split()) == 1)) is None


def test_inspection_error_can_only_unlock_the_affected_route():
    # Plan 23 omits D10. D06 feeds it directly. D07 needs an unvisited D11.
    clocks = miss.omit(study.geometry(), 0, (2, 3, 5, 6, 9, 11), {1, 2, 3, 5, 6, 9, 11}, 9)
    assert clocks[:, 5].tolist() == [100, 65, 100, 65, 100]
    assert clocks[:, 6].tolist() == [100, 80, 100, 100, 100]
    assert np.all(clocks[:, 9] > study.h.HORIZON)
    assert np.flatnonzero(clocks[2] != clocks[3]).tolist() == [5]


def test_every_shortened_order_matches_the_original_path_rule():
    g = study.geometry()
    checked = excluded = earlier = 0
    for row in rows:
        jobs = tuple(map(int, row["targets"].split()))
        visited = set(map(int, row["scans"].split()))
        if len(jobs) == 1:
            excluded += 1
            continue
        source = lab.storm((row, row))
        for site in jobs:
            keep = [i for i in jobs if i != site]
            new_order = source.release.copy()
            new_order[:, site] = len(source.rain)
            finish = new_order[lab.crew.PLANS.index("ready"), keep].max()
            new_order[0, keep] = finish
            expected = study.releases(g, replace(source, release=new_order))
            group, path, absent, cleared, outlet = miss.omit(g, source.at, jobs, visited, site)
            np.testing.assert_array_equal(group, expected[0])
            np.testing.assert_array_equal(path, expected[study.PLANS.index("path")])
            assert np.all(path <= cleared) and np.all(cleared <= absent)
            assert np.all(absent <= outlet) and np.all(outlet <= group)
            for i in np.flatnonzero(cleared != absent):
                assert site in study.downstream(i)
            assert np.all(group[keep] == finish) and group[site] == len(source.rain)
            checked += 1
            earlier += int(finish < source.release[0, site])
    snapshot = json.loads(miss.SNAPSHOT.read_bytes())
    assert (checked, excluded, earlier) == (
        snapshot["omissions"], snapshot["noCrew"], snapshot["earlierFinish"])


def test_missed_d09_matches_failed_job_only_under_the_same_reopening_clocks():
    row = next(r for r in rows if r["id"] == "55")
    g = study.geometry()
    source = lab.storm((row, row))
    original, rain, loss, stress = miss.loads(source)
    for base, rain_source, loss_source in (
            (rain, stress, original), (loss, original, stress)):
        np.testing.assert_array_equal(base.rain, rain_source.rain)
        np.testing.assert_array_equal(base.catchment, rain_source.catchment)
        np.testing.assert_array_equal(base.before, loss_source.before)
    assert stress.before[8] == .4
    case = miss.run_case(row)
    omit = case["missed"].tolist().index(8)
    # Keep the D09 crew in the independent control and give it zero recovery.
    # With D09 absent the D05 crew treats the route as unblocked, just as Basin
    # did with the failed but listed D09 job. The group finish is unchanged.
    after = stress.after.copy()
    after[8] = stress.before[8]
    plans = study.releases(g, stress)
    pipes, street = study.simulate(g, replace(stress, release=plans, after=after))
    indices = [study.PLANS.index(name) for name in ("together", "basin", "path")]
    np.testing.assert_allclose(case["spill"][omit, -1, :3],
                               pipes.spill[stress.at + 1:].sum(axis=0)[indices], rtol=0, atol=1e-9)
    np.testing.assert_allclose(case["peak"][omit, -1, :3],
                               street.series[stress.at // study.DT:].max(axis=0)[indices] * 100,
                               rtol=0, atol=1e-9)
    assert case["peak"][omit, -1, 1] - case["peak"][omit, -1, 0] > .6


def test_false_clearance_can_reduce_total_spill_and_raise_the_peak():
    case = miss.run_case(next(r for r in rows if r["id"] == "115"))
    i = case["missed"].tolist().index(9)
    absent, cleared = (miss.RULES.index(r) for r in ("missingScan", "falseClear"))
    spill = case["spill"][i, -1]
    peak = case["peak"][i, -1]
    assert spill[cleared].sum() < spill[absent].sum()
    assert spill[cleared, 9] - spill[absent, 9] == pytest.approx(7.595026, abs=1e-6)
    assert (peak[cleared] - peak[absent]) * 10 == pytest.approx(20.106377, abs=1e-6)
    result = miss.summarize({}, 0, case)
    html = miss.demo_html(result, case)
    payload = json.loads(html.split('<script id="data" type="application/json">')[1].split('</script>')[0])
    assert payload["seconds"][i][cleared][9] == -1
    assert payload["seconds"][i][cleared][4:6] == [55, 65]
    assert payload["peakMm"][i][-1][cleared] == peak[cleared] * 10
    assert payload["counts"] == result["loads"]


def test_results_cover_all_loads_and_remain_visible_after_removing_duplicates():
    data = json.loads(miss.SNAPSHOT.read_bytes())
    assert data["inputs"] == study.inputs()
    assert data["plans"] + data["noCrew"] == len(rows)
    keys = {(row["visits"], tuple(sorted(row["targets"].split())), site)
            for row in rows if len(row["targets"].split()) > 1 for site in row["targets"].split()}
    assert len(keys) == data["uniqueStress"]["trials"]
    assert set(data["loads"]) == set(miss.LOADS)
    for scores in [*data["loads"].values(), data["uniqueStress"]["scores"]]:
        for name, s in scores.items():
            assert s["outsideRouteRise"] == 0
            assert s["unchangedFinishRise"] == s["anyRise"]
            assert s["higherByOneMm"] <= s["higherPeaks"] <= s["anyRise"]
            if name in ("together", "missingScan", "outletsOnly"):
                assert s["anyRise"] == 0
    for name in ("path", "falseClear"):
        assert data["loads"]["recorded"][name]["anyRise"] == 0
        assert data["loads"]["stress"][name]["higherInlets"] == data["actions"][name]["earlyAboveMiss"]
        assert data["uniqueStress"]["scores"][name]["higherByOneMm"] > 0
