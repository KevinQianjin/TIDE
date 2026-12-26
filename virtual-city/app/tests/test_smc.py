"""R-16 acceptance tests for the SMC particle belief."""

from __future__ import annotations

import numpy as np
import pytest

from bbx.belief import ExactBelief
from bbx.contracts import Belief, Feature, Observation, Probe, SensorConfig, WorldSpec
from bbx.smc import ParticleBelief


class IndexPredictor:
    """Fast synthetic predictor keyed by the integer in each world label."""

    def __call__(self, worlds, probes):
        idx = np.fromiter((int(w.label[1:]) for w in worlds), dtype=np.float64, count=len(worlds))
        out = np.empty((len(worlds), len(probes), 3), dtype=np.float64)
        for j, probe in enumerate(probes):
            out[:, j, 0] = (idx % 50) * 0.1 + probe.entry * 0.01
            out[:, j, 1] = ((idx // 50) % 20) * 0.05 + probe.speed * 0.01
            out[:, j, 2] = 1.0 + probe.angle * 0.001
        return out


class StubPredictor:
    def __init__(self, table):
        self.table = {k: np.asarray(v, dtype=np.float64) for k, v in table.items()}

    def __call__(self, worlds, probes):
        return np.asarray(
            [[self.table[(w.label, p)] for p in probes] for w in worlds],
            dtype=np.float64,
        )


def test_particle_posterior_tv_distance_under_0_1_on_2000_worlds():
    worlds = [WorldSpec(label=f"W{i}") for i in range(2000)]
    predictor = IndexPredictor()
    probe = Probe(entry=0, angle=0.0, speed=2.0)
    sensor = SensorConfig(sigma_x=0.05, sigma_speed=0.05, sigma_time=0.05)
    true = worlds[1000]
    obs_vec = predictor([true], [probe])[0, 0]
    obs = Observation(float(obs_vec[0]), float(obs_vec[1]), float(obs_vec[2]))

    exact = ExactBelief(worlds, predictor).update(probe, obs, sensor)
    particle = ParticleBelief(worlds, predictor, n_particles=2000, seed=0).update(
        probe, obs, sensor
    )
    assert isinstance(particle, Belief)
    assert particle.posterior().sum() == pytest.approx(1.0, abs=1e-12)
    assert particle.ess <= 2000 + 1e-9

    index = {w.label: i for i, w in enumerate(worlds)}
    p_particle = np.zeros(len(worlds))
    for world, weight in zip(particle.worlds, particle.posterior(), strict=True):
        p_particle[index[world.label]] += weight
    tv = 0.5 * float(np.sum(np.abs(p_particle - exact.posterior())))
    assert tv < 0.1


def test_particle_belief_handles_family_over_20000_worlds():
    worlds = [WorldSpec(label=f"W{i}") for i in range(20001)]
    predictor = IndexPredictor()
    probe = Probe(entry=1, angle=15.0, speed=3.0)
    sensor = SensorConfig()
    belief = ParticleBelief(worlds, predictor, seed=0)
    assert len(belief.worlds) <= belief.n_particles < len(worlds)
    obs_vec = predictor([worlds[7]], [probe])[0, 0]
    obs = Observation(float(obs_vec[0]), float(obs_vec[1]), float(obs_vec[2]))
    before = belief.posterior().copy()

    updated = belief.update(probe, obs, sensor)

    assert updated is not belief
    np.testing.assert_array_equal(belief.posterior(), before)
    assert updated.posterior().sum() == pytest.approx(1.0, abs=1e-12)
    assert 0 <= updated.map_index() < len(updated.worlds)
    assert updated.entropy() >= 0.0


def test_ess_resampling_jitters_params_and_leaves_old_belief_intact():
    probe = Probe(entry=0, angle=0.0, speed=2.0)
    worlds = [
        WorldSpec(features=(Feature("peg", i, 0.45), Feature("wall", (i + 4) % 12, 0.9),
                            Feature("friction", (i + 8) % 12, 0.35)), label=f"W{i}")
        for i in range(4)
    ]
    predictor = StubPredictor(
        {
            ("W0", probe): [1.0, 2.0, 3.0],
            ("W1", probe): [5.0, 2.0, 3.0],
            ("W2", probe): [9.0, 2.0, 3.0],
            ("W3", probe): [13.0, 2.0, 3.0],
        }
    )
    sensor = SensorConfig(sigma_x=0.05, sigma_speed=0.05, sigma_time=0.05)
    belief = ParticleBelief(
        worlds, predictor, n_particles=4, seed=3, jitter=0.05, ess_threshold=0.9
    )
    before = belief.posterior().copy()
    updated = belief.update(probe, Observation(1.0, 2.0, 3.0), sensor)

    assert updated is not belief
    np.testing.assert_array_equal(belief.posterior(), before)
    assert updated.posterior().sum() == pytest.approx(1.0, abs=1e-12)
    assert updated.ess > 1.0
    params = [f.param for w in updated.worlds for f in w.features if f.kind == "peg"]
    assert any(abs(p - 0.45) > 1e-9 for p in params)


def test_smc_has_generated_eval_row(tmp_path, monkeypatch):
    from bbx.evals import run_eval
    from bbx.family import enumerate_family

    family = enumerate_family()[:12]
    monkeypatch.setattr("bbx.evals.enumerate_family", lambda: family)
    monkeypatch.setattr("bbx.evals.sample_family", lambda n, rng: family[:n])
    table = run_eval(2, 2, 0, tmp_path / "results.md")
    assert "| smc |" in table
