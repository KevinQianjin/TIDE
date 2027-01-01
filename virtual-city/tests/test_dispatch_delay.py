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


@pytest.mark.parametrize("extra", [0, 75, 80])
def test_checkpoint_replay_matches_uninterrupted_flow_and_street_depths(extra):
    early, full = max(pairs, key=lambda pair: float(pair[0]["afterCm"]))
    plant = study.plant_for(early)
    at = START + study.SECONDS * int(early["visits"])
    first, *others = map(int, full["targets"].split())
    method = study.Method("jet", first, tuple(others))
    plan = study.TimedJet("jet", first, tuple(others),
                          (int(full["visits"]) - int(early["visits"])) * study.SECONDS + extra)
    result = study.rollout(plant, at, plan)

    # Route continuously from time zero, using the full policy's absolute
    # decision time. No stored pipe volumes or water grid from the replay.
    finish = START + int(full["visits"]) * study.SECONDS + method.delay + extra
    pipes = route(plant.cases, plant.boundary[:at + HORIZON + 1],
                  catchment=plant.pipes.catchment, clear=first, additional=tuple(others),
                  delay=finish, restore=method.restore)
    water = streets(pipes)
    np.testing.assert_array_equal(result.pipes.volume, pipes.volume[at:])
    np.testing.assert_array_equal(result.pipes.spill, pipes.spill[at:])
    np.testing.assert_array_equal(result.surface.series, water.series[at // DT:])
    assert result.surface.peak[0] == water.series[at // DT:].max()
    assert study.score(result)[2] == 0
