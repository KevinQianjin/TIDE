"""R-10 acceptance tests for committed posterior-predictive counterfactuals."""

from __future__ import annotations

import json

import numpy as np
import pytest

from bbx.belief import ExactBelief, complete_counterfactual, predict_counterfactual
from bbx.contracts import EpisodeTrace, Observation, Probe, ProbeSpace, SensorConfig, WorldSpec
from bbx.family import enumerate_family, sample_family
from bbx.loop import run_episode
from bbx.selectors import RandomSelector
from bbx.sim import BoardSimulator

Z90 = 1.6448536269514722


class StubPredictor:
    def __init__(self, table: dict[tuple[str, Probe], list[float]]) -> None:
        self.table = {k: np.asarray(v, dtype=np.float64) for k, v in table.items()}

    def __call__(self, worlds, probes):
        return np.asarray(
            [[self.table[(w.label, p)] for p in probes] for w in worlds],
            dtype=np.float64,
        )


def test_concentrated_belief_mean_matches_simulator_within_3_sigma():
    family = enumerate_family()
    hidden = sample_family(1, rng=np.random.default_rng(0))[0]
    sim = BoardSimulator()
    sensor = SensorConfig()
    idx = family.index(hidden)
    log_prior = np.full(len(family), -1e9, dtype=np.float64)
    log_prior[idx] = 0.0
    belief = ExactBelief(family, sim.simulate_grid, log_prior=log_prior)
    probe = ProbeSpace().probes()[4]

    prediction = predict_counterfactual(belief, probe, sim.simulate_grid, sensor=sensor)

    expected = sim.simulate_grid([hidden], [probe])[0, 0]
    np.testing.assert_allclose(prediction["mean"], expected, atol=1e-9, rtol=0.0)
    assert prediction["probe"] == probe.to_dict()
    assert prediction["level"] == 0.9
    for c in range(3):
        lo, hi = prediction["interval"][c]
        assert lo <= prediction["mean"][c] <= hi

    actual = sensor.corrupt(sim.run(hidden, probe), sim.board, np.random.default_rng(0))
    actual_vec = actual.vector()
    for c in np.flatnonzero(sensor.mask()):
        assert abs(prediction["mean"][c] - actual_vec[c]) <= 3.0 * sensor.sigma()[c] + 1e-12

    record = complete_counterfactual(prediction, actual)
    assert record["actual"] == actual_vec.tolist()
    assert "actual" not in prediction
    json.dumps(record)


def test_posterior_predictive_mean_and_interval_with_stub_predictor():
    probe = Probe(entry=0, angle=0.0, speed=2.0)
    worlds = [WorldSpec(label="W0"), WorldSpec(label="W1")]
    predictor = StubPredictor(
        {
            ("W0", probe): [1.0, 2.0, 3.0],
            ("W1", probe): [5.0, 6.0, 7.0],
        }
    )
    belief = ExactBelief(worlds, predictor, log_prior=np.log(np.array([0.25, 0.75])))
    sensor = SensorConfig(sigma_x=1.0, sigma_speed=0.5, sigma_time=0.2, observe=(True, False, True))

    prediction = predict_counterfactual(belief, probe, predictor, sensor=sensor)

    mean = np.array([4.0, 5.0, 6.0])
    var_world = np.array([3.0, 3.0, 3.0])
    noise_var = np.array([1.0**2, 0.0, 0.2**2])
    half = Z90 * np.sqrt(var_world + noise_var)
    np.testing.assert_allclose(prediction["mean"], mean, atol=1e-12)
    for c in range(3):
        lo, hi = prediction["interval"][c]
        assert lo == pytest.approx(mean[c] - half[c], abs=1e-12)
        assert hi == pytest.approx(mean[c] + half[c], abs=1e-12)
    assert prediction["interval"][1][1] - prediction["interval"][1][0] < (
        prediction["interval"][0][1] - prediction["interval"][0][0]
    )


def test_three_counterfactual_entries_roundtrip_in_episode_meta():
    probe_a = Probe(entry=0, angle=0.0, speed=2.0)
    probe_b = Probe(entry=1, angle=0.0, speed=2.0)
    probe_c = Probe(entry=2, angle=0.0, speed=2.0)
    probes = [probe_a, probe_b, probe_c]
    worlds = [WorldSpec(label="W0"), WorldSpec(label="W1")]
    table = {}
    for probe in probes:
        table[("W0", probe)] = [1.0, 2.0, 3.0]
        table[("W1", probe)] = [4.0, 5.0, 6.0]
    predictor = StubPredictor(table)
    belief = ExactBelief(worlds, predictor, log_prior=np.log(np.array([0.5, 0.5])))
    sensor = SensorConfig()
    entries = []
    for probe in probes:
        pred = predict_counterfactual(belief, probe, predictor, sensor=sensor)
        actual = Observation(exit_x=2.5, exit_speed=3.5, flight_time=4.5)
        entries.append(complete_counterfactual(pred, actual))
    assert len(entries) >= 3

    trace = EpisodeTrace(scenario="counterfactual", seed=0, meta={"counterfactuals": entries})
    roundtrip = EpisodeTrace.from_json(trace.to_json())
    assert roundtrip == trace
    for entry in roundtrip.meta["counterfactuals"]:
        assert {"probe", "mean", "interval", "actual"} <= set(entry)


def test_run_episode_publishes_at_least_three_unexecuted_counterfactuals():
    family = enumerate_family()[:4]
    hidden = family[2]
    sim = BoardSimulator()
    trace = run_episode(
        hidden,
        sim,
        RandomSelector(seed=0),
        family=family,
        budget=2,
        seed=0,
    )
    records = trace.meta["counterfactuals"]
    assert len(records) >= 3
    executed = {step.probe for step in trace.steps}
    allowed = set(ProbeSpace().probes())
    for record in records:
        assert {"probe", "mean", "interval", "actual"} <= set(record)
        probe = Probe.from_dict(record["probe"])
        assert probe in allowed and probe not in executed
        assert len(record["mean"]) == 3
        assert len(record["interval"]) == 3
        np.testing.assert_allclose(record["actual"], sim.run(hidden, probe).vector(), atol=1e-9)
    EpisodeTrace.from_json(trace.to_json())
