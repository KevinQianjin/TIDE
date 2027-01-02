"""Check the separate synthetic timing study against its inputs and the full routing history."""
import csv
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import statistics

import numpy as np
import pytest

from harbour.flood.hydro import START, HORIZON, route
from harbour.flood.terrain import DT, streets

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("dispatch_delay", ROOT / "experiments/dispatch_delay.py")
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
raw = study.SOURCE.read_bytes()
pairs = list(study.pairs(raw))


def test_displayed_controls_match_the_paired_public_storm_scores():
    data = json.loads(study.SNAPSHOT.read_bytes())
    assert data["sourceSha256"] == hashlib.sha256(raw).hexdigest()
    assert data["synthetic"] is True and data["cases"] == len(pairs) == 15
    assert data["extraVisits"] == sum(int(f["visits"]) - int(w["visits"]) for w, f in pairs)
    assert data["horizonSeconds"] == HORIZON
    assert [d["extraSeconds"] for d in data["delays"]] == list(study.DELAYS)
    no_repair, immediate = data["noRepair"], data["delays"][0]
    for i, summary in enumerate([no_repair, immediate]):
        peaks = [float(pair[i]["afterCm"]) for pair in pairs]
        assert summary["meanPeakCm"] == pytest.approx(statistics.mean(peaks), abs=1e-6)
        assert summary["clogsLeft"] == sum(int(pair[i]["remaining"]) for pair in pairs)
    assert immediate["lowerPeaks"] == sum(float(f["afterCm"]) < float(w["afterCm"]) for w, f in pairs)
    # The dry cases still count in the means and in the untreated clog total.
    assert sum(float(w["afterCm"]) == 0 for w, _ in pairs) == 2
    assert no_repair["clogsLeft"] == 161 and immediate["clogsLeft"] == 0


def test_reported_transition_matches_the_timing_of_this_rain_pulse():
    data = json.loads(study.SNAPSHOT.read_bytes())
    rows = {r["extraSeconds"]: r for r in data["delays"]}
    edge = data["rainEndSeconds"] - data["firstFinishSeconds"]
    assert edge == 80
    assert [rows[s]["lowerByOneMm"] for s in (0, 60, 75, 80)] == [12, 9, 0, 0]
    assert all(0 <= r["lowerByOneMm"] <= r["lowerPeaks"] for r in rows.values())
    assert rows[edge - DT]["lowerPeaks"] == 7
    assert rows[edge - DT]["meanSpillM3"] < data["noRepair"]["meanSpillM3"]
    for extra, row in rows.items():
        if extra >= edge:
            assert row["lowerPeaks"] == 0 and row["clogsLeft"] == 0
            for key in ("meanPeakCm", "meanSpillM3"):
                assert row[key] == data["noRepair"][key]


def csv_rows(*rows):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def test_reject_mismatched_storm_scan_history_or_plan():
    early, full = pairs[0]
    assert list(study.pairs(csv_rows(full, early))) == [(early, full)]
    for changed in (dict(full, cells="all/0"), dict(full, scans="9"),
                    dict(full, option="pump"), dict(full, targets=""), dict(full, id="-1")):
        with pytest.raises(ValueError):
            list(study.pairs(csv_rows(early, changed)))
    with pytest.raises(ValueError, match="duplicate"):
        list(study.pairs(csv_rows(full, early, early)))


def test_rain_variants_leave_the_observed_intervals_and_input_unchanged():
    early, _ = pairs[0]
    at = START + study.SECONDS * int(early["visits"])
    boundary = study.plant_for(early).boundary
    original = boundary.copy()
    for seconds, percent in [study.ORIGINAL, *study.VARIANTS]:
        variant = study.future_rain(boundary, at, seconds, percent)
        np.testing.assert_array_equal(boundary, original)
        np.testing.assert_array_equal(variant[:at + 1], original[:at + 1])
        assert np.all(variant[at + 1:at + seconds + 1] == original[at] * percent / 100)
        assert not variant[at + seconds + 1:].any()
        if (seconds, percent) == study.ORIGINAL:
            np.testing.assert_array_equal(variant, original)
    for invalid in [(-1, 100), (270, 0), (270, 125), (330.0, 75), (210, 50.0)]:
        with pytest.raises(ValueError, match="rain setting"):
            study.future_rain(boundary, at, *invalid)
    with pytest.raises(ValueError, match="original constant"):
        study.future_rain(boundary, at + 1, *study.ORIGINAL)


def test_rain_sweep_covers_all_pairs_with_a_separate_control_for_each():
    reference = json.loads(study.SNAPSHOT.read_bytes())
    data = json.loads(study.RAIN_SNAPSHOT.read_bytes())
    assert data["sourceSha256"] == reference["sourceSha256"] == hashlib.sha256(raw).hexdigest()
    runs = [dict(reference, intensityPercent=100), *data["variants"]]
    settings = [(r["rainEndSeconds"], r["intensityPercent"]) for r in runs]
    assert sorted(settings) == [(s, p) for s in (210, 270, 330) for p in (50, 75, 100)]
    for run in runs:
        control = run["noRepair"]
        assert control["clogsLeft"] == reference["noRepair"]["clogsLeft"]
        assert [d["extraSeconds"] for d in run["delays"]] == list(study.DELAYS)
        for row in run["delays"]:
            assert row["clogsLeft"] == 0 and row["lowerPeaks"] >= 0
            assert 0 <= row.get("higherPeaks", 0) <= len(pairs) - row["lowerPeaks"]
            for key in ("meanPeakCm", "meanSpillM3"):
                assert 0 <= row[key] <= control[key]
            if row["lowerPeaks"] == 0 and row["extraSeconds"] + reference["firstFinishSeconds"] < run["rainEndSeconds"]:
                assert control["meanSpillM3"] - row["meanSpillM3"] >= .005


def test_longer_rain_can_hide_a_higher_peak_in_a_lower_mean(monkeypatch):
    monkeypatch.setattr(study, "DELAYS", (0, 30))
    run = study.experiment(raw, (330, 100))
    variants = json.loads(study.RAIN_SNAPSHOT.read_bytes())["variants"]
    expected = next(v for v in variants if (v["rainEndSeconds"], v["intensityPercent"]) == (330, 100))
    assert run["noRepair"] == expected["noRepair"]
    assert run["delays"] == [d for d in expected["delays"] if d["extraSeconds"] in study.DELAYS]
    now, later = run["delays"]
    assert now["meanPeakCm"] < later["meanPeakCm"] < run["noRepair"]["meanPeakCm"]
    assert now["lowerPeaks"] == 12 and now["higherPeaks"] == 1
    assert later["lowerPeaks"] == 13 and later.get("higherPeaks", 0) == 0


@pytest.mark.parametrize("extra,seconds,percent", [
    (0, 270, 100), (75, 270, 100), (80, 270, 100),
    (0, 210, 50), (80, 330, 75), (120, 330, 100),
])
def test_checkpoint_replay_matches_uninterrupted_flow_and_street_depths(extra, seconds, percent):
    early, full = max(pairs, key=lambda pair: float(pair[0]["afterCm"]))
    plant = study.plant_for(early)
    at = START + study.SECONDS * int(early["visits"])
    first, *others = map(int, full["targets"].split())
    method = study.Method("jet", first, tuple(others))
    plan = study.TimedJet("jet", first, tuple(others),
                          (int(full["visits"]) - int(early["visits"])) * study.SECONDS + extra)
    rain = study.future_rain(plant.boundary, at, seconds, percent)
    result = study.rollout(plant, at, plan, rain=rain)

    # Route continuously from time zero, using the full policy's absolute
    # decision time. No stored pipe volumes or water grid from the replay.
    finish = START + int(full["visits"]) * study.SECONDS + method.delay + extra
    intervals = np.arange(at + HORIZON + 1)
    continuous = np.where(intervals <= at, plant.boundary[:len(intervals)],
                          np.where(intervals <= at + seconds, plant.boundary.max() * percent / 100, 0))
    pipes = route(plant.cases, continuous,
                  catchment=plant.pipes.catchment, clear=first, additional=tuple(others),
                  delay=finish, restore=method.restore)
    water = streets(pipes)
    np.testing.assert_array_equal(result.pipes.volume, pipes.volume[at:])
    np.testing.assert_array_equal(result.pipes.spill, pipes.spill[at:])
    np.testing.assert_array_equal(result.surface.series, water.series[at // DT:])
    assert result.surface.peak[0] == water.series[at // DT:].max()
    assert study.score(result)[2] == 0
