"""Per-inlet dispatch results must reconcile with the original network-wide experiment."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pytest

from harbour.flood.hydro import N, START, HORIZON, code, route
from harbour.flood.forecast import EVENT_M3

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
try:
    import spill_map as study
finally:
    sys.path.pop(0)

timing = study.timing


def test_thresholds_ties_and_multiple_increases_in_a_single_storm():
    # Rows are storms. Only the first has both a net reduction and a local increase.
    base = np.array([[0, 0, 1], [0, 0, 0], [0, 1, 0], [0, EVENT_M3, 0]])
    jet = np.array([[EVENT_M3, .02, 0], [.03, 0, 0], [.0099, 0, 0], [0, 0, 0]])
    result = study.compare(base, jet)
    assert result["lessTotalWithIncrease"] == 1
    assert result["more"] == [2, 1, 0]
    assert result["less"] == [0, 2, 1]
    assert result["meanSpillM3"] == [.012475, .005, 0]
    with pytest.raises(ValueError, match="cohort"):
        study.compare(base, jet[:-1])


def test_maximum_is_a_positive_paired_change_even_when_the_mean_falls():
    base = np.array([[1., 1.]] * 5)
    jet = np.array([[1.6, .8]] + [[.8, .7]] * 4)
    result = study.compare(base, jet)
    assert result["meanSpillM3"][0] < 1
    assert result["maxRiseM3"] == [.6, 0.]
    assert result["more"] == [1, 0]


def test_reject_missing_or_invalid_spill():
    for vector in (np.zeros(N - 1), np.ones(N), np.full(N, np.nan), np.full(N, -1)):
        with pytest.raises(ValueError, match="all spill"):
            study.volumes([timing.Score(0., 0., 0, vector)])


def test_every_setting_reconciles_with_the_public_timing_study():
    data = json.loads(study.SNAPSHOT.read_bytes())
    base = json.loads(timing.SNAPSHOT.read_bytes())
    rain = json.loads(timing.RAIN_SNAPSHOT.read_bytes())
    assert data["sourceSha256"] == hashlib.sha256(timing.SOURCE.read_bytes()).hexdigest()
    assert data["cases"] == base["cases"] == 15 and data["synthetic"] is True
    assert data["inlets"] == [code(i) for i in range(N)]
    assert data["thresholdM3"] == EVENT_M3 == .01
    expected = [dict(base, intensityPercent=100), *rain["variants"]]
    for weather, ref in zip(data["settings"], expected, strict=True):
        for key in ("rainEndSeconds", "intensityPercent"):
            assert weather[key] == ref[key]
        assert len(weather["noRepair"]) == N and min(weather["noRepair"]) >= 0
        assert abs(sum(weather["noRepair"]) - ref["noRepair"]["meanSpillM3"]) < 7e-6
        for row, total in zip(weather["delays"], ref["delays"], strict=True):
            assert row["extraSeconds"] == total["extraSeconds"]
            assert len(row["meanSpillM3"]) == len(row["more"]) == len(row["less"]) == N
            assert min(row["meanSpillM3"]) >= 0
            assert len(row["maxRiseM3"]) == N and min(row["maxRiseM3"]) >= 0
            assert abs(sum(row["meanSpillM3"]) - total["meanSpillM3"]) < 7e-6
            assert 0 <= row["lessTotalWithIncrease"] <= min(data["cases"], sum(row["more"]))
            for more, less in zip(row["more"], row["less"], strict=True):
                assert 0 <= more <= data["cases"] and 0 <= less <= data["cases"] - more
            if row["extraSeconds"] + base["firstFinishSeconds"] >= weather["rainEndSeconds"]:
                assert sum(row["more"]) == sum(row["less"]) == 0
                assert row["meanSpillM3"] == weather["noRepair"]


def test_map_matches_continuous_pipe_routing_without_a_checkpoint():
    # Rebuild the full time line independently of forward(), replay(), score() and compare().
    settings = json.loads(study.SNAPSHOT.read_bytes())["settings"]
    pairs = list(timing.pairs(timing.SOURCE.read_bytes()))
    for seconds, percent, extra in [(270, 100, 0), (330, 75, 80)]:
        control, repair = [], []
        for early, full in pairs:
            plant = timing.plant_for(early)
            at = START + int(early["visits"]) * timing.SECONDS
            first, *others = map(int, full["targets"].split())
            method = timing.Method("jet", first, tuple(others))
            finish = START + int(full["visits"]) * timing.SECONDS + method.delay + extra
            rain = np.zeros(at + HORIZON + 1)
            rain[1:at + 1] = plant.boundary.max()
            rain[at + 1:at + seconds + 1] = plant.boundary.max() * percent / 100
            action = dict(clear=first, additional=tuple(others), delay=finish, restore=method.restore)
            for group, options in ((control, {}), (repair, action)):
                pipes = route(plant.cases, rain, catchment=plant.pipes.catchment, **options)
                group.append(pipes.spill[at + 1:, 0].sum(axis=0))
        scenario = next(v for v in settings if (v["rainEndSeconds"], v["intensityPercent"]) == (seconds, percent))
        row = next(r for r in scenario["delays"] if r["extraSeconds"] == extra)
        np.testing.assert_allclose(scenario["noRepair"], np.mean(control, axis=0), atol=5.01e-7, rtol=0)
        np.testing.assert_allclose(row["meanSpillM3"], np.mean(repair, axis=0), atol=5.01e-7, rtol=0)
        change = np.subtract(repair, control)
        assert row["more"] == (change >= .01).sum(axis=0).tolist()
        assert row["less"] == (change <= -.01).sum(axis=0).tolist()
        assert row["lessTotalWithIncrease"] == sum(max(d) >= .01 and sum(d) < -1e-8 for d in change)
        if seconds == 270:
            assert row["lessTotalWithIncrease"] == 5
            assert row["less"][4] == row["more"][4] == 5
            assert row["meanSpillM3"][4] < scenario["noRepair"][4]
