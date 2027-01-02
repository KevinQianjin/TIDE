"""Cross-check layout replays against the installed routing and street solvers."""
import hashlib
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


@pytest.mark.parametrize("links,width", [(original, 870), (original, 650), (alternate, 870), (alternate, 650)])
def test_full_trajectory_matches_checkpoint_solver(monkeypatch, links, width):
    early, full = max(pairs, key=lambda pair: float(pair[0]["afterCm"]))
    s = layouts.storm((early, full))
    g = layouts.geometry(links, width)
    pipes, surface = layouts.replay(g, s)
    targets = tuple(map(int, full["targets"].split()))
    inspection = timing.SECONDS * (int(full["visits"]) - int(early["visits"]))
    plans = crew.schedules(targets, inspection)
    # Only this test uses the new geometry in the original segmented solver.
    for name, value in [("OFF", g.offset), ("VOL", g.volume), ("RATE", g.rate),
                        ("ROUTE", g.routes), ("MAXIMUM", g.maximum), ("FULL", g.full)]:
        monkeypatch.setattr(h, name, value)
    plant = timing.plant_for(early)
    for k, plan in enumerate(crew.PLANS):
        expected = crew.staged(plant, s.at, s.rain, plans[plan])
        for field in ("volume", "flow", "spill"):
            np.testing.assert_array_equal(getattr(pipes, field)[s.at:, k], getattr(expected.pipes, field)[:, 0])
        np.testing.assert_allclose(surface.series[s.at // DT:, k], expected.surface.series[:, 0],
                                   atol=1e-12, rtol=0)
        np.testing.assert_array_equal(pipes.after[k], expected.pipes.after[0])
    assert surface.relative < 1e-8 and pipes.budget_error()[1] < 1e-8


def test_paired_metrics_count_a_storm_once_before_rounding():
    volumes = np.zeros((2, 3, h.N))
    volumes[:, 0, 2] = 1
    volumes[0, 1, :2] = [.01, .03]
    volumes[1, 1, :2] = [.009, .009]
    peaks = np.array([[1, 1.0000002, 1], [2, 1, 2]])
    scores = layouts.compare(volumes, peaks)["outlet"]
    assert scores["byInlet"] == [1, 1] + [0] * (h.N - 2)
    assert scores["higherPeaks"] == scores["higherInlets"] == scores["lowerTotalWithRise"] == 1
    assert scores["higherTotals"] == 0 and scores["worstRiseM3"] == .03


def test_published_layouts_cover_every_pair_and_reproduce_original_control():
    data = json.loads(layouts.SNAPSHOT.read_bytes())
    assert data["sourceSha256"] == hashlib.sha256(raw).hexdigest()
    assert data["cases"] == len(pairs) and data["synthetic"] is True
    assert data["options"] == list(map(list, layouts.OPTIONS))
    rows = data["layouts"]
    assert [(tuple(r["to"]), r["outletMm"]) for r in rows] == list(product(product(*layouts.OPTIONS), layouts.WIDTHS))
    ref = json.loads(crew.SNAPSHOT.read_bytes())["settings"][0]["delays"][0]
    for key in crew.PLANS:
        for metric in ("meanPeakCm", "meanSpillM3"):
            assert rows[0][key][metric] == ref[key][metric]
    for r in rows:
        for plan in ("outlet", "ready"):
            values = r[plan]
            assert len(values["byInlet"]) == h.N
            assert max(values["byInlet"]) <= values["higherInlets"] <= sum(values["byInlet"])
            assert 0 <= values["lowerTotalWithRise"] <= values["higherInlets"] <= len(pairs)
            assert 0 <= values["higherTotals"] <= len(pairs) and 0 <= values["higherPeaks"] <= len(pairs)
    assert rows[0]["outlet"]["higherInlets"] == 0
    assert rows[1]["outlet"]["higherPeaks"] > 0
    assert rows[1]["outlet"]["lowerTotalWithRise"] > 0
    assert rows[1]["outlet"]["byInlet"][10] == rows[1]["outlet"]["higherInlets"]
