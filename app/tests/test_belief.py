"""R-03 acceptance tests for ExactBelief, using a stub predictor (no simulator)."""

from __future__ import annotations

import numpy as np
import pytest

from bbx.belief import ExactBelief, is_model_invalid, predictive_p_value
from bbx.contracts import Observation, Probe, SensorConfig, WorldSpec

PROBE = Probe(entry=0, angle=0.0, speed=2.0)
PROBE_B = Probe(entry=1, angle=0.0, speed=2.0)


class StubPredictor:
    """Predictor backed by a dict of noiseless vectors keyed by (world label, probe)."""

    def __init__(self, table: dict[tuple[str, Probe], list[float]]) -> None:
        self.table = {k: np.asarray(v, dtype=np.float64) for k, v in table.items()}

    def __call__(self, worlds, probes):
        return np.asarray(
            [[self.table[(w.label, p)] for p in probes] for w in worlds],
            dtype=np.float64,
        )


def _two_world_fixture():
    worlds = [WorldSpec(label="W0"), WorldSpec(label="W1")]
    predictor = StubPredictor(
        {
            ("W0", PROBE): [1.0, 2.0, 3.0],
            ("W1", PROBE): [2.0, 2.0, 3.0],
            ("W0", PROBE_B): [5.0, 2.0, 3.0],
            ("W1", PROBE_B): [5.0, 2.0, 3.0],
        }
    )
    return worlds, predictor


def test_two_world_hand_computed_bayes():
    worlds, predictor = _two_world_fixture()
    sensor = SensorConfig(sigma_x=0.5, sigma_speed=0.5, sigma_time=0.5)
    belief = ExactBelief(worlds, predictor)
    obs = Observation(exit_x=1.0, exit_speed=2.0, flight_time=3.0)

    updated = belief.update(PROBE, obs, sensor)

    # log-likelihoods, dropping constants: W0 -> 0, W1 -> -0.5 * ((1-2)/0.5)^2 = -2.
    log_w1 = -2.0
    p0 = 1.0 / (1.0 + np.exp(log_w1))
    p1 = np.exp(log_w1) / (1.0 + np.exp(log_w1))
    np.testing.assert_allclose(updated.posterior(), [p0, p1], atol=1e-12, rtol=0.0)


def test_unobserved_channel_does_not_change_posterior():
    worlds, predictor = _two_world_fixture()
    sensor = SensorConfig(sigma_x=0.5, sigma_speed=0.5, sigma_time=0.5, observe=(True, False, True))
    belief = ExactBelief(worlds, predictor)

    a = belief.update(PROBE, Observation(exit_x=1.0, exit_speed=2.0, flight_time=3.0), sensor)
    b = belief.update(PROBE, Observation(exit_x=1.0, exit_speed=99.0, flight_time=3.0), sensor)

    np.testing.assert_allclose(a.posterior(), b.posterior(), atol=1e-15, rtol=0.0)


def test_posterior_sums_to_one():
    worlds, predictor = _two_world_fixture()
    belief = ExactBelief(worlds, predictor)
    np.testing.assert_allclose(belief.posterior(), [0.5, 0.5], atol=1e-15)
    assert belief.posterior().sum() == pytest.approx(1.0, abs=1e-15)

    updated = belief.update(PROBE, Observation(1.5, 2.0, 3.0), SensorConfig())
    assert updated.posterior().sum() == pytest.approx(1.0, abs=1e-15)


def test_entropy_falls_after_informative_observation():
    worlds, predictor = _two_world_fixture()
    belief = ExactBelief(worlds, predictor)
    assert belief.entropy() == pytest.approx(1.0, abs=1e-12)

    updated = belief.update(PROBE, Observation(1.0, 2.0, 3.0), SensorConfig())
    assert updated.entropy() < belief.entropy()


def test_update_returns_new_belief_and_leaves_old_intact():
    worlds, predictor = _two_world_fixture()
    belief = ExactBelief(worlds, predictor)
    before_post = belief.posterior().copy()
    before_entropy = belief.entropy()

    updated = belief.update(PROBE, Observation(1.0, 2.0, 3.0), SensorConfig())

    assert updated is not belief
    np.testing.assert_array_equal(belief.posterior(), before_post)
    assert belief.entropy() == before_entropy
    assert not np.allclose(updated.posterior(), before_post)


def test_map_index_is_argmax():
    worlds, predictor = _two_world_fixture()
    belief = ExactBelief(worlds, predictor)
    updated = belief.update(PROBE, Observation(1.0, 2.0, 3.0), SensorConfig())
    assert updated.map_index() == 0


def test_timeout_observation_uses_vector_encoding():
    worlds = [WorldSpec(label="W0"), WorldSpec(label="W1")]
    predictor = StubPredictor(
        {
            ("W0", PROBE): [-1.0, 0.0, 4.0],
            ("W1", PROBE): [-1.0, 0.0, 3.0],
            ("W0", PROBE_B): [-1.0, 0.0, 4.0],
            ("W1", PROBE_B): [-1.0, 0.0, 3.0],
        }
    )
    sensor = SensorConfig(sigma_x=0.5, sigma_speed=0.5, sigma_time=0.5)
    obs = Observation(exit_x=-1.0, exit_speed=0.0, flight_time=4.0, timeout=True)
    updated = ExactBelief(worlds, predictor).update(PROBE, obs, sensor)
    assert updated.map_index() == 0
    assert updated.posterior()[0] > 0.5


def test_predictive_p_value_flags_observation_inconsistent_with_belief():
    worlds, predictor = _two_world_fixture()
    sensor = SensorConfig(sigma_x=1.0, sigma_speed=1.0, sigma_time=1.0)
    belief = ExactBelief(worlds, predictor, log_prior=np.array([0.0, -1e9]))

    in_model = Observation(exit_x=1.0, exit_speed=2.0, flight_time=3.0)
    assert predictive_p_value(belief, PROBE, in_model, sensor) > 0.9
    assert not is_model_invalid(belief, PROBE, in_model, sensor)

    shifted = Observation(exit_x=9.0, exit_speed=2.0, flight_time=3.0)
    assert predictive_p_value(belief, PROBE, shifted, sensor) < 1e-6
    assert is_model_invalid(belief, PROBE, shifted, sensor)


def test_predictive_p_value_ignores_unobserved_channels_and_honours_alpha():
    worlds, predictor = _two_world_fixture()
    sensor = SensorConfig(sigma_x=1.0, sigma_speed=1.0, sigma_time=1.0, observe=(True, False, False))
    belief = ExactBelief(worlds, predictor, log_prior=np.array([0.0, -1e9]))
    obs = Observation(exit_x=1.0, exit_speed=99.0, flight_time=99.0)
    assert predictive_p_value(belief, PROBE, obs, sensor) == pytest.approx(1.0, abs=1e-12)
    assert not is_model_invalid(belief, PROBE, obs, sensor)

    two_sigma = Observation(exit_x=3.0, exit_speed=2.0, flight_time=3.0)
    p = predictive_p_value(belief, PROBE, two_sigma, sensor)
    assert p == pytest.approx(0.0455002638963584, abs=1e-12)
    assert is_model_invalid(belief, PROBE, two_sigma, sensor, alpha=0.05)
    assert not is_model_invalid(belief, PROBE, two_sigma, sensor, alpha=0.01)
