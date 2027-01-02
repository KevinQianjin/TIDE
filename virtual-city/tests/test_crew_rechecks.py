"""Check paid downstream inspection without changing the service observer."""
import json
from pathlib import Path
import sys

import numpy as np
import pytest

from harbour.flood import drawdown, hydro as h

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
try:
    import crew_rechecks as experiment
finally:
    sys.path.pop(0)

lab = experiment.lab
study = experiment.study
rows = list(lab.crew.other_jets(lab.timing.SOURCE.read_bytes()))


@pytest.mark.parametrize("loss", (0., 6., 60., 100.))
def test_isolated_traces_reproduce_the_service_model_on_original_pipes(loss):
    g = lab.geometry(h.DEST, 870)
    case = h.Case.from_points((i, loss) for i in range(h.N) if loss)
    observed = experiment.drawdowns(g, h.D, h.factors((case,))[0])
    np.testing.assert_allclose(observed, drawdown.response((case,))[0], rtol=0, atol=1e-9)
    other = experiment.drawdowns(study.geometry(), study.DIAMETERS, h.factors((case,))[0])
    same = [*range(8), 10]
    np.testing.assert_allclose(other[same], observed[same], rtol=0, atol=1e-9)
    if loss == 0:
        assert not np.array_equal(other[8], observed[8])
        np.testing.assert_allclose(np.maximum(1., .032 * observed[:, 2:]) + np.zeros_like(observed),
                                   drawdown.LOCAL_SD, rtol=0, atol=1e-9)


def test_meter_uses_only_the_selected_site_and_the_clear_calibration():
    g = study.geometry()
    before = np.ones(h.N)
    clear = experiment.measurements(g, before, 23)
    before[9] = .4
    readings = experiment.measurements(g, before, 23)
    assert readings[:, 9].all()
    np.testing.assert_array_equal(readings, experiment.measurements(g, before, 23))
    same = np.arange(h.N) != 9
    np.testing.assert_array_equal(readings[:, same], clear[:, same])
    normal = np.ones((1, 3)) * 100
    for z, expected in [(3.49, False), (3.51, True)]:
        sample = normal - z / np.sqrt(3.)
        assert experiment.alarms(sample, normal, np.ones((1, 1))).item() == expected


def test_reject_unpaid_inspections_or_unrequested_work():
    g = study.geometry()
    assert experiment.choose(g, (2, 5), (2, 5)) == (9,)
    with pytest.raises(ValueError, match="budget"):
        experiment.choose(g, (2, 5), (2, 5, 9, 9, 9))
    with pytest.raises(ValueError, match="budget"):
        experiment.choose(g, (2, 5), (*range(12), 1, 3))
    with pytest.raises(ValueError, match="Unexpected"):
        experiment.dispatch(g, (2, 5), (9,), (10,))


def test_every_schedule_uses_the_public_order_and_finishes_checks_before_first_crew():
    g = study.geometry()
    for row in rows:
        visits = tuple(map(int, row["scans"].split()))
        for _, jobs, checks in experiment.orders_for(g, row):
            group, base, *_ = experiment.miss.schedule(g, 0, jobs, set(visits))
            assert set(checks) == {j for i in jobs if base[i] < group[i] for j in study.downstream(i)}
            assert not set(jobs) & set(checks)
            assert int(row["visits"]) + len(checks) <= experiment.blind.CAP
            delay = len(checks) * experiment.blind.SECONDS
            assert delay <= min(lab.crew.schedules(jobs, 0)["ready"].values())
            control, together, delayed, serial, overlap, added = experiment.dispatch(g, jobs, checks, ())
            np.testing.assert_array_equal(control, base)
            np.testing.assert_array_equal(together, group)
            np.testing.assert_array_equal(serial, delayed)
            np.testing.assert_array_equal(overlap, base)
            np.testing.assert_array_equal(added, base)
            np.testing.assert_array_equal(delayed[list(jobs)], base[list(jobs)] + delay)
            if checks:
                combined = (*jobs, *checks)
                clocks = experiment.dispatch(g, jobs, checks, checks)
                _, expected, *_ = experiment.miss.schedule(g, delay, combined, set(combined))
                np.testing.assert_array_equal(clocks[3, list(combined)], expected[list(combined)])
                assert np.all(clocks[4, list(checks)] >= delay)
                np.testing.assert_array_equal(clocks[5, list(jobs)], base[list(jobs)])
                for site in checks:
                    assert clocks[5, site] == delay + lab.crew.Method("jet", site).delay


def test_d10_repair_cannot_leave_early_on_a_recheck():
    g = study.geometry()
    path, group, delayed, serial, overlap, added = experiment.dispatch(g, (2, 5), (9,), (9,))
    assert path[5] == 65 and group[5] == 85
    assert delayed[5] == 75 and delayed[9] > h.HORIZON
    assert serial[5] == 95 and overlap[5] == 85
    assert serial[9] == overlap[9] == 75
    assert added[5] == 65 and added[9] == 75


def test_flags_outside_selected_sites_have_no_effect_on_the_physical_replay():
    g = study.geometry()
    row = next(r for r in rows if r["id"] == "23")
    order = next(j for j in experiment.orders_for(g, row) if j[0] == 9)
    storm = study.stress(lab.storm((row, row)))
    flags = np.zeros((3, h.N), dtype=bool)
    flags[1, 9] = True
    flags[2, :] = True
    flags[2, list(order[2])] = False
    result = experiment.outcomes(g, storm, 23, [order], flags)
    assert {r.flagged: r.repeats for r in result} == {(): 2, (9,): 1}
    original = study.releases(g, storm)[study.PLANS.index("path")]
    corrected = next(r for r in result if r.flagged)
    np.testing.assert_array_equal(corrected.clocks[4] <= h.HORIZON, original < len(storm.rain))
    assert corrected.clocks[4, 9] == len(order[2]) * experiment.blind.SECONDS + 65
    assert corrected.spill[4].sum() < corrected.spill[0].sum()


def test_delay_and_replanning_can_be_separated_from_the_new_repair():
    # Plan 126. D05 reopens at 55 s without a D09 work order. D09 can be
    # repaired at 70 s after inspecting D09 and D10, before the 100 s finish.
    row = next(row for row in rows if row["id"] == "126")
    g = study.geometry()
    order = next(r for r in experiment.orders_for(g, row) if r[0] == 8)
    assert order[2] == (8, 9)
    storm = study.stress(lab.storm((row, row)))
    flags = np.zeros((2, h.N), dtype=bool)
    flags[0, 8] = True
    flags[1, 9] = True
    cases = experiment.outcomes(g, storm, 126, [order], flags)
    hit = next(t for t in cases if t.flagged == (8,))
    wrong = next(t for t in cases if t.flagged == (9,))
    np.testing.assert_array_equal(hit.clocks[4:, 8], [70, 70])
    np.testing.assert_array_equal(hit.clocks[4:, 4], [100, 55])
    assert hit.spill[4].sum() < hit.spill[0].sum() and hit.peak[4] > hit.peak[0] + 1
    assert hit.spill[5].sum() < hit.spill[4].sum() and hit.peak[5] == hit.peak[0]
    # An unnecessary repair at a clear site must have no effect if the
    # original schedule is unchanged. The missed restriction remains in place.
    np.testing.assert_array_equal(wrong.spill[5], wrong.spill[0])
    assert wrong.peak[5] == wrong.peak[0]


def test_snapshot_accounts_for_every_order_and_every_noise_draw():
    g = study.geometry()
    data = json.loads(experiment.SNAPSHOT.read_bytes())
    assert data["inputs"] == experiment.inputs()
    orders = [order for row in rows for order in experiment.orders_for(g, row)]
    checked = [(site, checks) for site, _, checks in orders if checks]
    assert data["orders"] == len(checked)
    assert data["checks"] == sum(len(sites) for _, sites in checked)
    assert len(orders) == data["orders"] + sum(data["noChecks"].values())
    assert len(orders) + data["noCrew"] == len(rows) + sum(len(r["targets"].split()) for r in rows)
    assert set(data["loads"]) == set(experiment.miss.LOADS)
    for name, groups in data["loads"].items():
        assert groups["complete"]["trials"] == sum(i < 0 for i, _ in checked) * experiment.REPEATS
        assert groups["onRoute"]["trials"] == sum(i in s for i, s in checked) * experiment.REPEATS
        assert sum(row["trials"] for row in groups.values()) == len(checked) * experiment.REPEATS
        for key, row in groups.items():
            if key != "onRoute":
                assert row["recovered"] == 0
                assert not row["addOnly"]["higherTotals"] and not row["addOnly"]["lowerTotals"]
            elif name in ("lossOnly", "stress"):
                assert row["recovered"] == row["trials"]
            for rule in (*experiment.RULES[1:], "addOnlyVsTogether", "addOnlyVsOverlap"):
                stats = row[rule]
                assert stats["higherTotals"] + stats["lowerTotals"] <= row["trials"]
                assert stats["higherByOneMm"] + stats["lowerByOneMm"] <= row["trials"]
                assert stats["higherByOneMm"] <= stats["higherPeaks"]
        for key, row in groups.items():
            if name in ("recorded", "lossOnly"):
                rain = data["loads"]["rainOnly" if name == "recorded" else "stress"][key]
                assert rain["recovered"] == row["recovered"]
                assert rain["unnecessaryJobs"] == row["unnecessaryJobs"]
    stress = data["loads"]["stress"]["onRoute"]
    assert stress["addOnly"]["lowerTotals"] == stress["trials"]
    assert stress["addOnly"]["higherPeaks"] == stress["addOnly"]["higherInlets"] == 0
    pair = stress["addOnlyVsOverlap"]
    assert pair["lowerByOneMm"] > 0 and pair["higherByOneMm"] > 0
    assert pair["meanDeltaM3"] < 0 < pair["meanDeltaMm"]
