"""R-13 acceptance for the CLI change scenario and generated change metrics."""

from __future__ import annotations

from bbx.cli import main
from bbx.contracts import EpisodeTrace
from bbx.evals import run_eval
from bbx.family import enumerate_family


def test_cli_change_scenario_detects_and_recovers(capsys):
    assert main(["demo", "--scenario", "change"]) == 0
    trace = EpisodeTrace.from_json(capsys.readouterr().out)

    assert trace.scenario == "change"
    assert trace.changed_at == 4
    assert trace.detected_at is not None
    assert 0 < trace.detected_at - trace.changed_at <= 2
    assert trace.recovered_at is not None and trace.recovered_at <= len(trace.steps)
    assert trace.detected_at in trace.meta["invalid_steps"]
    assert len(trace.steps) == 8
    assert EpisodeTrace.from_json(trace.to_json()) == trace


def test_cli_control_scenario_has_no_false_alarm(capsys):
    assert main(["demo", "--scenario", "control"]) == 0
    trace = EpisodeTrace.from_json(capsys.readouterr().out)

    assert trace.scenario == "control"
    assert trace.changed_at is trace.detected_at is trace.recovered_at is None
    assert trace.meta["invalid_steps"] == []


def test_eval_results_report_change_latency(tmp_path, monkeypatch):
    family = enumerate_family()[:12]
    monkeypatch.setattr("bbx.evals.enumerate_family", lambda: family)
    monkeypatch.setattr("bbx.evals.sample_family", lambda n, rng: family[:n])
    out = tmp_path / "results.md"
    table = run_eval(2, 5, 0, out)
    assert table == out.read_text(encoding="utf8")
    assert "change_latency" in table
    assert "false_alarm_rate" in table
    assert "nan" not in table.lower()
