"""Cross-check layout replays against the installed routing and street solvers."""
import hashlib
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np
import pytest

from harbour.flood import hydro as h
from harbour.flood.terrain import DT

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
try:
    import crew_layouts as layouts
finally:
    sys.path.pop(0)

crew = layouts.crew
timing = crew.timing
raw = timing.SOURCE.read_bytes()
pairs = list(timing.pairs(raw))
original = tuple(h.DEST.tolist())
alternate = tuple(opts[-1] for opts in layouts.OPTIONS)


def test_geometry_is_downhill_complete_and_does_not_change_the_live_lab():
    assert [i for i, opts in enumerate(layouts.OPTIONS) if len(opts) == 2] == [0, 1, 3, 4, 5, 7]
    assert len(set(product(*layouts.OPTIONS))) == 64
    for i, choices in enumerate(layouts.OPTIONS):
        if i == 10:
            assert choices == (h.N,)
            continue
        # Build the neighbourhood independently in physical coordinates.
        neighbours = {j for j in range(h.N) if h.Z[j] > h.Z[i] and
                      tuple(abs(h.XZ[j] - h.XZ[i])) in {(0, 64), (70, 0)}}
        assert set(choices) == neighbours

    base = layouts.geometry(original, 870)
    other = layouts.geometry(alternate, 650)
    for field, ref in [(base.routes, h.ROUTE), (base.full, h.FULL), (base.offset, h.OFF),
                       (base.maximum, h.MAXIMUM), (base.volume, h.VOL), (base.rate, h.RATE)]:
        np.testing.assert_array_equal(field, ref)
    ratios = h.D.copy()
    ratios[10] = .65
    ratios /= h.D
    length = np.linalg.norm(h.XZ[list(alternate)] - h.XZ[:h.N], axis=1)
    slope = (h.Z[list(alternate)] - h.Z[:h.N]) / length
    np.testing.assert_allclose(other.full, h.FULL * ratios**(8/3) * np.sqrt(slope / h.SLOPE))
    np.testing.assert_allclose(other.maximum, h.AREA[-1] * ratios**2 * length + h.SHAFT * h.Z[:h.N])
    assert h.D[10] == .87
    with pytest.raises(ValueError):
        layouts.geometry((0, *original[1:]), 870)
    with pytest.raises(ValueError):
        layouts.geometry(original, 0)


def test_capacity_rule_uses_every_downstream_link_and_waits_for_its_crew():
    # D09 -> D10 -> D11, plus an unrelated later crew. Moving D06 to D07
    # removes its flow from D10 and allows D09 to reopen with D11.
    ready = {8: 50, 9: 60, 10: 75, 3: 100}
    redirected = (*original[:5], 6, *original[6:])
    base = layouts.geometry(original, 870)
    wide = layouts.geometry(redirected, 870)
    narrow = layouts.geometry(redirected, 650)
    assert layouts.inflow_bound(base)[9] > base.full[9]
    assert layouts.inflow_bound(wide)[9] < wide.full[9]
    assert layouts.inflow_bound(wide)[10] < wide.full[10]
    assert layouts.inflow_bound(narrow)[10] > narrow.full[10]
    assert layouts.capacity_schedule(base, ready) == {8: 100, 9: 75, 10: 75, 3: 100}
    assert layouts.capacity_schedule(wide, ready) == {8: 75, 9: 75, 10: 75, 3: 100}
    assert layouts.capacity_schedule(narrow, ready) == {8: 100, 9: 100, 10: 75, 3: 100}
    # D10 is not a repair target here, but its capacity still matters.
    assert layouts.capacity_schedule(base, {8: 50, 3: 100})[8] == 100
    assert layouts.capacity_schedule(wide, {8: 50, 3: 100})[8] == 50
    # At equality the feeder may open. A smaller rating holds it back.
    exact = wide.full.copy()
    exact[10] = layouts.inflow_bound(wide)[10]
    assert layouts.capacity_schedule(replace(wide, full=exact), ready)[8] == 75
    exact[10] = np.nextafter(exact[10], 0)
    assert layouts.capacity_schedule(replace(wide, full=exact), ready)[8] == 100


def test_capacity_never_reads_storm_truth_or_changes_the_original_schedules():
    storms = [layouts.storm(pair) for pair in pairs]
    for links in product(*layouts.OPTIONS):
        for width in layouts.WIDTHS:
            g = layouts.geometry(links, width)
            for s in storms:
                with_plan = layouts.with_capacity(g, s)
                assert np.array_equal(with_plan.release[:-1], s.release)
                group, _, ready, capacity = with_plan.release
                assert (ready <= capacity).all() and (capacity <= group).all()
                # Follow each public path separately, from the target to OUT.
                for i in np.flatnonzero(ready < len(s.rain)):
                    j = links[i]
                    earliest = ready[i]
                    while j != h.N:
                        bound = sum(g.full[k] for k, dest in enumerate(links) if dest == j) + h.A[j] * 180
                        if bound > g.full[j]:
                            earliest = group[i]
                            break
                        if ready[j] < len(s.rain):
                            earliest = max(earliest, ready[j])
                        j = links[j]
                    assert capacity[i] == earliest
    s = storms[0]
    altered = replace(s, before=None, after=None, catchment=None, rain=np.zeros_like(s.rain))
    assert np.array_equal(layouts.with_capacity(g, s).release, layouts.with_capacity(g, altered).release)


def test_other_dispatch_matches_recorded_peak_when_sample_interval_does_not_divide_clock():
    row = next(r for r in crew.other_jets(raw) if int(r["visits"]) == 13)
    s = layouts.storm((row, row))
    assert s.at % crew.SAMPLE and len(s.rain) == s.at + h.HORIZON + 1
    out = layouts.evaluate((original, 870), [s], [float(row["afterCm"])])
    assert out["together"]["meanPeakCm"] == round(float(row["afterCm"]), 6)
    with pytest.raises(ValueError, match="recorded service peaks"):
        layouts.evaluate((original, 870), [s], [-1.])


@pytest.mark.parametrize("links,width", [(original, 870), (original, 650), (alternate, 870), (alternate, 650)])
def test_full_trajectory_matches_checkpoint_solver(monkeypatch, links, width):
    early, full = max(pairs, key=lambda pair: float(pair[0]["afterCm"]))
    s = layouts.storm((early, full))
    g = layouts.geometry(links, width)
    pipes, surface = layouts.replay(g, layouts.with_capacity(g, s))
    targets = tuple(map(int, full["targets"].split()))
    inspection = timing.SECONDS * (int(full["visits"]) - int(early["visits"]))
    plans = crew.schedules(targets, inspection)
    plans["capacity"] = layouts.capacity_schedule(g, plans["ready"])
    # Only this test uses the new geometry in the original segmented solver.
    for name, value in [("OFF", g.offset), ("VOL", g.volume), ("RATE", g.rate),
                        ("ROUTE", g.routes), ("MAXIMUM", g.maximum), ("FULL", g.full)]:
        monkeypatch.setattr(h, name, value)
    plant = timing.plant_for(early)
    for k, plan in enumerate(layouts.PLANS):
        expected = crew.staged(plant, s.at, s.rain, plans[plan])
        for field in ("volume", "flow", "spill"):
            np.testing.assert_array_equal(getattr(pipes, field)[s.at:, k], getattr(expected.pipes, field)[:, 0])
        np.testing.assert_allclose(surface.series[s.at // DT:, k], expected.surface.series[:, 0],
                                   atol=1e-12, rtol=0)
        np.testing.assert_array_equal(pipes.after[k], expected.pipes.after[0])
    assert surface.relative < 1e-8 and pipes.budget_error()[1] < 1e-8


def test_paired_metrics_count_a_storm_once_before_rounding():
    volumes = np.zeros((2, len(layouts.PLANS), h.N))
    volumes[:, 0, 2] = 1
    volumes[0, 1, :2] = [.01, .03]
    volumes[1, 1, :2] = [.009, .009]
    peaks = np.array([[1, 1.0000002, 1, 1], [2, 1, 2, 2]])
    scores = layouts.compare(volumes, peaks)["outlet"]
    assert scores["byInlet"] == [1, 1] + [0] * (h.N - 2)
    assert scores["higherPeaks"] == scores["higherInlets"] == scores["lowerTotalWithRise"] == 1
    assert scores["higherTotals"] == 0 and scores["worstRiseM3"] == .03


def test_published_layouts_cover_every_pair_and_reproduce_original_control():
    data = json.loads(layouts.SNAPSHOT.read_bytes())
    assert data["sourceSha256"] == hashlib.sha256(raw).hexdigest()
    assert data["cases"] == len(pairs) and data["synthetic"] is True
    assert data["maxRainMmH"] == layouts.MAX_RAIN
    assert data["options"] == list(map(list, layouts.OPTIONS))
    rows = data["layouts"]
    storms = [layouts.storm(pair) for pair in pairs]
    assert [(tuple(r["to"]), r["outletMm"]) for r in rows] == list(product(product(*layouts.OPTIONS), layouts.WIDTHS))
    ref = json.loads(crew.SNAPSHOT.read_bytes())["settings"][0]["delays"][0]
    for key in crew.PLANS:
        for metric in ("meanPeakCm", "meanSpillM3"):
            assert rows[0][key][metric] == ref[key][metric]
    for r in rows:
        g = layouts.geometry(r["to"], r["outletMm"])
        early = sum(layouts.with_capacity(g, s).release[-1] < s.release[0] for s in storms)
        np.testing.assert_array_equal(early, r["capacity"]["earlyByInlet"])
        assert r["capacity"]["outletCapacityM3s"] == round(float(g.full[10]), 6)
        assert r["capacity"]["outletBoundM3s"] == round(float(layouts.inflow_bound(g)[10]), 6)
        for plan in ("outlet", "ready", "capacity"):
            values = r[plan]
            assert len(values["byInlet"]) == h.N
            assert max(values["byInlet"]) <= values["higherInlets"] <= sum(values["byInlet"])
            assert 0 <= values["lowerTotalWithRise"] <= values["higherInlets"] <= len(pairs)
            assert 0 <= values["higherTotals"] <= len(pairs) and 0 <= values["higherPeaks"] <= len(pairs)
    assert rows[0]["outlet"]["higherInlets"] == 0
    assert rows[1]["outlet"]["higherPeaks"] > 0
    assert rows[1]["outlet"]["lowerTotalWithRise"] > 0
    assert rows[1]["outlet"]["byInlet"][10] == rows[1]["outlet"]["higherInlets"]
    assert rows[1]["capacity"]["higherInlets"] == rows[1]["capacity"]["higherPeaks"] == 0
    # D06 -> D07 with the narrower outlet exposes a real tradeoff.
    redirect = next(r for r in rows if r["outletMm"] == 650 and
                    r["to"] == [*original[:5], 6, *original[6:]])
    assert redirect["capacity"]["meanPeakCm"] > redirect["outlet"]["meanPeakCm"]
    assert redirect["capacity"]["higherInlets"] < redirect["outlet"]["higherInlets"]
