"""R-19 tests for the cost-aware EIG selector and probes_to_decision metric."""

from __future__ import annotations

import numpy as np
import pytest

from bbx.belief import ExactBelief
from bbx.contracts import Board, EpisodeTrace, Observation, Probe, ProbeSpace, Selection, SensorConfig, WorldSpec
from bbx.loop import run_episode
from bbx.metrics import probes_to_decision
from bbx.selectors import DecisionStopRule, ExpectedInfoGainPerCostSelector, ExpectedInfoGainSelector

A = Probe(entry=0, angle=0.0, speed=2.0)
B = Probe(entry=1, angle=0.0, speed=2.0)


class Stub:
    def __init__(self):
        self.table = {
            ("W0", A): [2.0, 2.0, 1.0],
            ("W1", A): [3.0, 2.0, 1.0],
            ("W0", B): [1.0, 2.0, 1.0],
            ("W1", B): [8.0, 2.0, 1.0],
        }

    def __call__(self, worlds, probes):
        return np.asarray([[self.table[(w.label, p)] for p in probes] for w in worlds])


def test_eig_per_cost_matches_eig_at_unit_cost_and_rejects_bad_cost():
    worlds = [WorldSpec(label="W0"), WorldSpec(label="W1")]
    predictor = Stub()
    belief = ExactBelief(worlds, predictor)
    sensor = SensorConfig(sigma_x=1.0, sigma_speed=1.0, sigma_time=1.0)

    expected = ExpectedInfoGainSelector().select(belief, [A, B], sensor, predictor)
    costly = ExpectedInfoGainPerCostSelector().select(belief, [A, B], sensor, predictor)
    assert costly.probe == expected.probe == B
    assert costly.rationale["criterion"] == "eig_per_cost"
    assert costly.rationale["cost"] == pytest.approx(1.0)
    assert costly.rationale["info_per_cost"] == pytest.approx(
        costly.rationale["expected_info_bits"] / 1.0
    )
    tuned = ExpectedInfoGainPerCostSelector(cost=lambda p: 10.0 if p == B else 0.01)
    assert tuned.select(belief, [A, B], sensor, predictor).probe == A
    with pytest.raises(ValueError, match="positive"):
        ExpectedInfoGainPerCostSelector(cost=0.0).select(belief, [A, B], sensor, predictor)


def test_probes_to_decision_uses_map_confidence():
    trace = EpisodeTrace("eval", 0, meta={
        "posteriors": [{"0": 0.6, "1": 0.4}, {"0": 0.95, "1": 0.05}],
    })
    assert probes_to_decision(trace) == 2
    assert probes_to_decision(trace, threshold=0.99) == 3


def test_decision_stop_certifies_shared_action_and_rejects_changeable_action():
    shared = np.array([
        [[1.0, 4.0, 1.0], [2.0, 1.0, 1.0]],
        [[3.0, 3.0, 1.0], [4.0, 2.0, 1.0]],
    ])
    rule = DecisionStopRule(shared)
    assert rule.action(np.array([0.5, 0.5])) == 0
    assert rule.can_stop(np.array([0.5, 0.5]))
    assert probes_to_decision(EpisodeTrace("eval", 0, meta={"posteriors": []}), rule=rule) == 0

    changeable = shared.copy()
    changeable[1, 0, 1] = 0.5
    changeable[1, 1, 1] = 4.0
    rule = DecisionStopRule(changeable)
    assert not rule.can_stop(np.array([0.5, 0.5]))
    assert not rule.can_stop(np.array([1.0, 0.0]))  # rounded zero may revive
    assert rule.can_stop(np.array([1.0, 0.0]), possible=np.array([True, False]))
    trace = EpisodeTrace("eval", 0, meta={"posteriors": [
        {"0": 0.5, "1": 0.5}, {"0": 1.0},
    ]})
    assert probes_to_decision(trace, rule=rule) == 3


def test_episode_stops_before_probe_only_when_decision_is_invariant():
    worlds = [WorldSpec(label="W0"), WorldSpec(label="W1")]
    space = ProbeSpace(n_entries=2, angles=(0.0,), speeds=(2.0,))
    probes = space.probes()
    shared = np.array([
        [[1.0, 4.0, 1.0], [2.0, 1.0, 1.0]],
        [[3.0, 3.0, 1.0], [4.0, 2.0, 1.0]],
    ])

    class Judge:
        board = Board()

        def __init__(self, grid):
            self.grid = grid
            self.calls = 0

        def simulate_grid(self, family, actions):
            return self.grid[np.ix_([worlds.index(w) for w in family],
                                    [probes.index(p) for p in actions])]

        def run(self, world, probe):
            self.calls += 1
            x, speed, time = self.grid[worlds.index(world), probes.index(probe)]
            return Observation(float(x), float(speed), float(time))

    class First:
        name = "first"

        def select(self, belief, actions, sensor, predictor):
            return Selection(actions[0])

    judge = Judge(shared)
    trace = run_episode(worlds[0], judge, First(), family=worlds,
                        probe_space=space, budget=2, decision_rule=DecisionStopRule(shared))
    assert trace.meta["stopped_for_decision"] is True
    assert trace.steps == ()
    # Counterfactuals are judge-only scoring after the stop.
    assert judge.calls == len(trace.meta["counterfactuals"])

    changeable = shared.copy()
    changeable[1, 0, 1] = 0.5
    changeable[1, 1, 1] = 4.0
    judge = Judge(changeable)
    trace = run_episode(worlds[0], judge, First(), family=worlds,
                        probe_space=space, budget=1, decision_rule=DecisionStopRule(changeable))
    assert len(trace.steps) == 1
    assert trace.meta["stopped_for_decision"] is False

    changeable[1, 0, 0] = 10.0
    changeable[1, 1, 0] = 11.0
    judge = Judge(changeable)
    trace = run_episode(worlds[0], judge, First(), family=worlds,
                        probe_space=space, budget=2, decision_rule=DecisionStopRule(changeable))
    assert len(trace.steps) == 2
    assert trace.meta["stopped_for_decision"] is False


def test_rounded_zero_can_revive_after_an_allowed_observation():
    worlds = [WorldSpec(label='W0'), WorldSpec(label='W1')]
    grid = np.array([
        [[1.0, 4.0, 1.0], [1.0, 1.0, 1.0]],
        [[10.0, 1.0, 1.0], [10.0, 4.0, 1.0]],
    ])

    def predict(candidates, probes):
        all_probes = [A, B]
        return grid[np.ix_([worlds.index(w) for w in candidates],
                           [all_probes.index(p) for p in probes])]

    belief = ExactBelief(worlds, predict)
    sensor = SensorConfig(sigma_x=0.05, sigma_speed=1e6, sigma_time=1.0)
    first = belief.update(A, Observation(1.0, 4.0, 1.0), sensor)
    assert first.posterior()[1] == 0.0
    rule = DecisionStopRule(grid)
    assert not rule.can_stop(first.posterior(), possible=np.isfinite(first._log_weights))
    revived = first.update(A, Observation(10.0, 1.0, 1.0), sensor)
    assert revived.posterior()[1] == pytest.approx(0.5)


def test_a29_real_board_counterexample_never_certifies_rounded_zero():
    from bbx.family import enumerate_family
    from bbx.loop import _candidate_belief
    from bbx.sim import BoardSimulator

    family = enumerate_family()
    worlds = [family[0], family[120]]
    sim, probes = BoardSimulator(), ProbeSpace().probes()
    grid = sim.simulate_grid(worlds, probes)
    belief, rule = _candidate_belief(grid, probes), DecisionStopRule(grid)
    first = belief.update(probes[19], sim.run(worlds[0], probes[19]), SensorConfig())
    assert first.posterior()[1] == 0.0
    assert rule.action(first.posterior()) == 2
    assert not rule.can_stop(first.posterior(), possible=np.isfinite(first._log_weights))
    second = first.update(probes[15], sim.run(worlds[1], probes[15]), SensorConfig())
    assert rule.action(second.posterior()) == 11
