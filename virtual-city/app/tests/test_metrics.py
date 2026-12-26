from pathlib import Path
from hashlib import sha256
import re
import ast

import numpy as np
import pytest

from bbx.contracts import EpisodeTrace, ProbeSpace
from bbx.cli import main
from bbx.evals import BASELINES, check_report, held_out, run_eval
from bbx.family import enumerate_family
from bbx.loop import run_episode
from bbx.metrics import change_latency, counterfactual_error, expected_calibration_error, probes_to_identify
from bbx.selectors import RandomSelector
from bbx.sim import BoardSimulator


def test_resistor_physics_and_identifiability():
    from bbx.contracts import Simulator
    from bbx.identify import equivalence_classes
    from bbx.resistors import ResistorSimulator, networks

    sim = ResistorSimulator()
    assert isinstance(sim, Simulator)
    family = networks()
    assert len(set(family)) == 12
    probes = ProbeSpace().probes()
    grid = sim.simulate_grid(family, probes)
    assert grid.shape == (12, 27, 3)
    assert grid.dtype == np.float64
    for i, world in enumerate(family):
        kind, scale = world.label.split(":")
        for j, probe in enumerate(probes):
            np.testing.assert_allclose(grid[i, j], sim.run(world, probe).vector())
            # The driving-point voltage is independently calculable by series
            # and parallel reduction, including the two paths around a ring.
            hops = 3 + ProbeSpace().angles.index(probe.angle) - probe.entry
            factor = {"chain": hops, "ring": hops * (6 - hops) / 6, "star": 2, "mesh": 2}
            expected = probe.speed * float(scale) * factor[kind]
            assert grid[i, j, probe.entry] == pytest.approx(expected)
    # 2 mA from node 0 to node 3, 0.2 kOhm per chain edge.
    np.testing.assert_allclose(grid[0, 0], [1.2, .8, .4])
    np.testing.assert_allclose(grid[:, 2], 2 * grid[:, 0])
    classes = equivalence_classes(family, probes, sim.simulate_grid)
    assert sorted(map(len, classes)) == [1] * 6 + [2] * 3
    assert all({"star", "mesh"} == {family[i].label.split(":")[0] for i in group}
               for group in classes if len(group) == 2)


def test_resistor_cli_and_shared_inference(tmp_path, monkeypatch):
    from bbx import evals
    calls = []

    def observe(*args, **kwargs):
        trace = run_episode(*args, **kwargs)
        assert args[0].label not in trace.to_json()
        calls.append(args[2].name)
        return trace

    monkeypatch.setattr(evals, "run_episode", observe)
    out = tmp_path / "results.md"
    command = ["eval", "--domain", "resistors", "--n-worlds", "3", "--out", str(out)]
    assert main(command) == 0
    assert len(calls) == 3 * len(BASELINES)
    first = out.read_bytes()
    assert main(command) == 0
    assert first == out.read_bytes()
    for name in BASELINES:
        assert f"| resistors/{name} |" in first.decode()
    for module in ("belief", "selectors"):
        source = Path(evals.__file__).with_name(module + ".py").read_text(encoding="utf8")
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [getattr(node, "module", None) or "", *(a.name for a in node.names)]
                assert all("sim" not in name.split(".") for name in names)


def test_identification_uses_class_mass_and_budget_penalty():
    trace = EpisodeTrace("eval", 0, meta={
        "true_class": [0, 1],
        "posteriors": [{"2": .95, "1": .05}, {"0": .5, "1": .4, "2": .1}],
    })
    assert probes_to_identify(trace) == 2
    assert probes_to_identify(trace, .91) == 3


def test_rmse_and_ece_include_unit_confidence():
    assert counterfactual_error(np.array([0, 3]), np.array([0, 1])) == pytest.approx(2**.5)
    assert expected_calibration_error(
        np.array([.1, .1, .9, 1.]), np.array([0, 1, 1, 0])
    ) == pytest.approx(.425)


def test_paired_probes_and_map_only():
    family = enumerate_family()[:10]
    args = dict(family=family, budget=8, seed=4, episode_index=2)
    sim = BoardSimulator()
    traces = [run_episode(family[0], sim, RandomSelector(0), map_only=flag, **args)
              for flag in (False, True)]
    assert traces[0].steps[0].observation == traces[1].steps[0].observation
    assert all(len(row) == 1 for row in traces[1].meta["posteriors"])
    probes = held_out(traces, ProbeSpace().probes(), np.random.default_rng(0))
    assert len(probes) == 20
    assert not set(probes).intersection(step.probe for t in traces for step in t.steps)


def test_latency_uses_detection_as_recovery_origin():
    trace = EpisodeTrace("eval", 0, changed_at=4, detected_at=6, recovered_at=9)
    assert change_latency(trace) == {"detected_after": 2, "recovered_after": 3}
    assert change_latency(EpisodeTrace("eval", 0)) == {
        "detected_after": None, "recovered_after": None,
    }


def test_small_eval_repeats(tmp_path, monkeypatch):
    family = enumerate_family()[:12]
    monkeypatch.setattr("bbx.evals.enumerate_family", lambda: family)
    monkeypatch.setattr("bbx.evals.sample_family", lambda n, rng: family[:n])
    out = tmp_path / "results.md"
    table = run_eval(3, 2, 1, out)
    assert table == out.read_text(encoding="utf8") == run_eval(3, 2, 1, out)
    for name in BASELINES:
        assert f"| {name} |" in table
    assert "nan" not in table.lower()
    expanded = run_eval(3, 2, 1, out, all_models=True)
    rows = {r.split("|")[1].strip(): r.split("|")[2:-1]
            for r in expanded.splitlines() if r.startswith("| ")}
    for name in ("eig", "random"):
        point = rows[name + "_map_forecast"]
        assert point[:3] == rows[name][:3]
        assert point[-1] == rows[name][-1]
    assert expanded == run_eval(3, 2, 1, out, all_models=True)
    board, marker, _ = expanded.partition("## Resistors")
    assert marker and "| resistors/eig_map_forecast |" in expanded
    refreshed = run_eval(3, 2, 1, out, domain="resistors")
    assert refreshed.startswith(board + marker)
    assert refreshed.count(marker) == 1
    out.write_text(refreshed.replace("seed=1", "seed=2"), encoding="utf8")
    with pytest.raises(ValueError, match="results changed"):
        run_eval(3, 2, 1, out, domain="resistors")


def test_report_check_rejects_edited_evidence_and_results(tmp_path, capsys):
    docs = Path(__file__).resolve().parents[1] / "docs"
    brief = tmp_path / "brief.md"
    report = tmp_path / "results.md"
    original = (docs / "00-BRIEF.md").read_text(encoding="utf8")
    report.write_text((docs / "RESULTS.md").read_text(encoding="utf8"), encoding="utf8")
    args = ["report-check", "--brief", str(brief), "--results", str(report)]
    brief.write_text(original, encoding="utf8")
    assert main(args) == 0
    head, evidence = original.split("## Evidence", 1)
    for label in ("Source:", "| C1 |", "| C2 |", "| C3 |"):
        line = next(s for s in evidence.splitlines() if s.startswith(label))
        changed = re.sub(r"(?<!\w)\d+(?:\.\d+)?", "999", line, count=1)
        brief.write_text(head + "## Evidence" + evidence.replace(line, changed), encoding="utf8")
        assert main(args) == 1
        assert "failed" in capsys.readouterr().err
    brief.write_text(original, encoding="utf8")
    edited = report.read_text(encoding="utf8").replace("seed=", "seed=9", 1)
    report.write_text(edited, encoding="utf8")
    assert main(args) == 1
    assert "changed" in capsys.readouterr().err


def test_resistor_refresh_after_board_only_report_has_one_oracle(tmp_path):
    out = tmp_path / "results.md"
    run_eval(1, 2, 0, out)
    refreshed = run_eval(1, 2, 0, out, domain="resistors")
    assert refreshed.count("## optimal-policy oracle\n") == 1
    assert refreshed.count("## Resistors\n") == 1


def test_release_check_requires_all_c4_metrics_and_full_sections(tmp_path):
    docs = Path(__file__).resolve().parents[1] / "docs"
    brief = tmp_path / "brief.md"
    results = tmp_path / "results.md"
    original_brief = (docs / "00-BRIEF.md").read_text(encoding="utf8")
    original_report = (docs / "RESULTS.md").read_text(encoding="utf8")
    body = original_report.rpartition("\n<!-- sha256: ")[0]

    def write_signed(content):
        results.write_text(content + f"\n<!-- sha256: {sha256(content.encode()).hexdigest()} -->\n",
                           encoding="utf8")

    brief.write_text(original_brief, encoding="utf8")
    write_signed(body)
    check_report(brief, results)

    c4 = next(line for line in original_brief.splitlines() if line.startswith("| C4 | detection latency;"))
    cell = c4.split(" | ")[2]
    brief.write_text(original_brief.replace(c4, c4.replace(cell, cell.split(" · ")[0])),
                     encoding="utf8")
    with pytest.raises(ValueError, match="C4 must quote"):
        check_report(brief, results)
    brief.write_text(original_brief, encoding="utf8")

    board, marker, resistor = body.partition("## Resistors")
    assert marker
    write_signed(board + marker + re.sub(r"N=\d+ episodes", "N=1 episodes", resistor, count=1))
    with pytest.raises(ValueError, match="resistor section seed, N, or budget"):
        check_report(brief, results)

    missing = "\n".join(line for line in body.splitlines()
                        if not line.startswith("| resistors/eig_map_forecast |"))
    write_signed(missing)
    with pytest.raises(ValueError, match="missing board or resistor row"):
        check_report(brief, results)
