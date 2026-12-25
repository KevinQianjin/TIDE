import numpy as np
import pytest

from bbx.cli import main
from bbx.contracts import (
    ChangeEvent, EpisodeTrace, ProbeSpace, Selection, SensorConfig, check_parallel_batches,
)
from bbx.family import enumerate_family, sample_family
from bbx.identify import equivalence_classes
from bbx.loop import _candidate_belief, replay_observations, run_episode
from bbx.selectors import ExpectedInfoGainSelector
from bbx.sim import BoardSimulator


def test_selector_only_sees_opaque_candidates():
    family = enumerate_family()[:4]
    hidden = family[2]
    sim = BoardSimulator()
    probes = ProbeSpace().probes()
    sensor = SensorConfig()
    expected = sim.simulate_grid(family, probes)
    calls = []

    class Spy:
        name = "spy"

        def select(self, belief, probes, sensor, predictor):
            assert hidden not in belief.worlds
            assert all(not world.features for world in belief.worlds)
            assert all(arg != hidden for arg in (belief, probes, sensor, predictor))
            np.testing.assert_allclose(predictor(belief.worlds[::-1], probes[:2]), expected[::-1, :2])
            calls.append(belief.posterior())
            return Selection(probes[0], {"call": len(calls)})

    trace = run_episode(hidden, sim, Spy(), family=family, budget=2, sensor=sensor)
    assert len(calls) == len(trace.steps) == 2
    assert trace.steps[0].observation == sensor.corrupt(
        sim.run(hidden, probes[0]), sim.board, np.random.default_rng(0)
    )
    assert trace.steps[-1].rationale == {"call": 2}
    assert "features" not in trace.to_json()
    assert EpisodeTrace.from_json(trace.to_json()) == trace


def test_observations_only_replay_reproduces_episode_posteriors():
    family = enumerate_family()[:12]
    sim = BoardSimulator()
    probes = ProbeSpace().probes()
    prior = _candidate_belief(sim.simulate_grid(family, probes), probes)
    trace = run_episode(family[4], sim, ExpectedInfoGainSelector(), family=family,
                        prior=prior, budget=3, scenario='mini')
    readings = [(step.probe, step.observation) for step in trace.steps]
    assert all(not world.features for world in prior.worlds)
    assert replay_observations(readings, prior) == trace.meta['posteriors']


def test_mini_demo(capsys):
    assert main(["demo", "--scenario", "mini", "--budget", "6"]) == 0
    trace = EpisodeTrace.from_json(capsys.readouterr().out)
    assert trace.seed == 0 and trace.scenario == "mini"
    assert len(trace.steps) == 6
    family = enumerate_family()
    assert trace.meta["n_worlds"] == len(family)
    for step, row in zip(trace.steps, trace.meta["posteriors"], strict=True):
        p = np.array(list(row.values()))
        assert p.sum() == pytest.approx(1)
        assert -p @ np.log2(p) == pytest.approx(step.entropy_after, abs=1e-10)
    hidden = sample_family(1, rng=np.random.default_rng(0))[0]
    inferred = family[int(max(row, key=row.get))]
    assert equivalence_classes(
        [hidden, inferred], ProbeSpace().probes(), BoardSimulator().simulate_grid
    ) == [[0, 1]]


def test_ambiguous_pair_stops_without_spending_a_probe(capsys):
    assert main(["demo", "--scenario", "ambig", "--budget", "6"]) == 0
    output = capsys.readouterr().out
    assert "constructed prior restricted" in output
    assert "NO PROBE IN PROBE SPACE SEPARATES 2 WORLDS" in output
    assert "first added launch:" in output
    trace = EpisodeTrace.from_json(output[output.index("{"):])
    assert trace.meta["n_worlds"] == 2
    assert trace.meta["stopped_for_ambiguity"] is True
    assert trace.steps == ()
    assert trace.meta["counterfactuals"] == []


def test_ambiguity_stop_keeps_probing_distinguishable_worlds():
    worlds = enumerate_family()
    pair = [worlds[0], worlds[-1]]
    sim = BoardSimulator()
    assert equivalence_classes(pair, ProbeSpace().probes(), sim.simulate_grid) == [[0], [1]]
    trace = run_episode(pair[0], sim, ExpectedInfoGainSelector(), family=pair,
                        budget=1, scenario="ambig", stop_on_unidentifiable=True)
    assert len(trace.steps) == 1
    assert trace.meta["stopped_for_ambiguity"] is False


def test_change_and_control_use_the_same_monitor():
    sim = BoardSimulator()
    family = enumerate_family()[::110]
    probes = ProbeSpace().probes()
    grid = sim.simulate_grid(family, probes)
    # Pick two real worlds with a clearly observable difference on a repeated probe.
    i, j = np.unravel_index(np.argmax(abs(grid[:, :, 0] - grid[0, :, 0])), grid.shape[:2])
    candidates = [family[0], family[i]]

    class Repeat:
        name = "repeat"

        def select(self, belief, probes, sensor, predictor):
            assert all(not world.features for world in belief.worlds)
            return Selection(probes[j])

    options = dict(family=candidates, budget=6, scenario="change")
    control = run_episode(candidates[0], sim, Repeat(), **options)
    changed = run_episode(candidates[0], sim, Repeat(), change=ChangeEvent(4, candidates[1]), **options)
    assert control.meta["invalid_steps"] == []
    assert control.detected_at is control.recovered_at is None
    assert changed.steps[:4] == control.steps[:4]
    assert changed.changed_at == 4
    assert changed.meta["invalid_steps"] == [5]
    assert changed.detected_at == changed.recovered_at == 5
    assert changed.meta["posteriors"][-1]["1"] >= .9
    assert changed == EpisodeTrace.from_json(changed.to_json())
    public_prior = _candidate_belief(sim.simulate_grid(candidates, probes), probes)
    for trace in (control, changed):
        readings = [(step.probe, step.observation) for step in trace.steps]
        assert replay_observations(readings, public_prior) == trace.meta['posteriors']


def test_parallel_choices_precede_judge_and_use_one_prior():
    family = enumerate_family()[:4]
    hidden = family[2]
    calls = []
    events = []

    class Judge(BoardSimulator):
        def simulate_grid(self, worlds, probes):
            return BoardSimulator().simulate_grid(worlds, probes)

        def run_parallel(self, world, pair):
            events.append("judge")
            assert pair == ProbeSpace().probes()[:2]
            return tuple(super(Judge, self).run(world, p) for p in pair)

        def run(self, world, probe):
            # Only the final held-out checks may use the scalar judge.
            assert len(calls) == 4
            return super().run(world, probe)

    class Spy:
        name = "spy"

        def select(self, belief, probes, sensor, predictor):
            events.append("choose")
            assert hidden not in belief.worlds and all(not w.features for w in belief.worlds)
            assert predictor is belief.predictor
            if len(calls) % 2:
                assert belief is calls[-1]
                assert ProbeSpace().probes()[0] not in probes
            elif calls:
                assert belief is not calls[-1]
            calls.append(belief)
            return Selection(probes[0], {"call": len(calls)})

    trace = run_episode(hidden, Judge(), Spy(), family=family, budget=4, scenario="parallel")
    assert events == ["choose", "choose", "judge"] * 2
    assert [s.rationale["call"] for s in trace.steps] == [1, 2, 3, 4]
    assert len(trace.meta["posteriors"]) == 4
    assert trace.meta["probe_batches"] == [
        {"steps": [1, 2], "selection_after_step": 0},
        {"steps": [3, 4], "selection_after_step": 2},
    ]
    assert trace.meta["probe_mode"] == "parallel"
    assert EpisodeTrace.from_json(trace.to_json()) == trace
    check_parallel_batches(trace)
    rng = np.random.default_rng(0)
    sim = BoardSimulator()
    for step in trace.steps:
        assert step.observation == SensorConfig().corrupt(
            sim.run(hidden, step.probe), sim.board, rng
        )


def test_parallel_boundaries_and_scalar_default():
    from bbx.selectors import ExpectedInfoGainSelector

    family = enumerate_family()[:3]
    args = (family[0], BoardSimulator(), ExpectedInfoGainSelector())
    options = dict(family=family, scenario="parallel")
    with pytest.raises(ValueError, match="even"):
        run_episode(*args, **options, budget=3)
    with pytest.raises(ValueError, match="between"):
        run_episode(*args, **options, budget=4, change=ChangeEvent(1, family[1]))
    with pytest.raises(ValueError, match="distinct"):
        run_episode(*args, **options, probe_space=ProbeSpace(1, (0,), (2,)))
    empty = run_episode(*args, **options, budget=0)
    check_parallel_batches(empty)
    assert not empty.steps and empty.meta["probe_batches"] == empty.meta["posteriors"] == []
    scalar = run_episode(*args, family=family, budget=1)
    assert "probe_mode" not in scalar.meta and "probe_batches" not in scalar.meta
    assert scalar == run_episode(*args, family=family, budget=1, scenario="mini")


def test_parallel_cli(monkeypatch, capsys):
    def pair(self, world, probes):
        return tuple(self.run(world, p) for p in probes)

    if not hasattr(BoardSimulator, "run_parallel"):
        monkeypatch.setattr(BoardSimulator, "run_parallel", pair, raising=False)
    assert main(["demo", "--scenario", "parallel", "--budget", "6", "--seed", "0"]) == 0
    trace = EpisodeTrace.from_json(capsys.readouterr().out)
    assert trace.scenario == "parallel" and len(trace.meta["probe_batches"]) == 3
    check_parallel_batches(trace)
