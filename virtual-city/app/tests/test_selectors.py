"""R-05 acceptance tests for the three selectors, using a stub predictor."""

from __future__ import annotations

import json
import math

import numpy as np
import pytest

from bbx.belief import ExactBelief
from bbx.contracts import Observation, Probe, SensorConfig, WorldSpec
from bbx.selectors import (
    ExpectedInfoGainSelector,
    MaxDisagreementSelector,
    RandomSelector,
)

PROBE_A = Probe(entry=0, angle=0.0, speed=2.0)
PROBE_B = Probe(entry=1, angle=0.0, speed=2.0)
SENSOR = SensorConfig(sigma_x=1.0, sigma_speed=1.0, sigma_time=1.0)


class StubPredictor:
    def __init__(self, table: dict[tuple[str, Probe], list[float]]) -> None:
        self.table = {k: np.asarray(v, dtype=np.float64) for k, v in table.items()}

    def __call__(self, worlds, probes):
        return np.asarray(
            [[self.table[(w.label, p)] for p in probes] for w in worlds],
            dtype=np.float64,
        )


def _toy():
    """2 worlds x 2 probes: only probe B separates the worlds."""
    worlds = [WorldSpec(label="W0"), WorldSpec(label="W1")]
    predictor = StubPredictor(
        {
            ("W0", PROBE_A): [3.0, 2.0, 1.0],
            ("W1", PROBE_A): [3.0, 2.0, 1.0],
            ("W0", PROBE_B): [2.0, 2.0, 1.0],
            ("W1", PROBE_B): [5.0, 2.0, 1.0],
        }
    )
    belief = ExactBelief(worlds, predictor)
    return worlds, predictor, belief, [PROBE_A, PROBE_B]


def _obs_from_vector(v: np.ndarray) -> Observation:
    if v[0] < 0:
        return Observation(exit_x=-1.0, exit_speed=0.0, flight_time=float(v[2]), timeout=True)
    return Observation(exit_x=float(v[0]), exit_speed=float(v[1]), flight_time=float(v[2]))


def test_eig_and_disagreement_choose_separating_probe():
    _, predictor, belief, probes = _toy()

    eig = ExpectedInfoGainSelector().select(belief, probes, SENSOR, predictor)
    dis = MaxDisagreementSelector().select(belief, probes, SENSOR, predictor)

    assert eig.probe == PROBE_B
    assert dis.probe == PROBE_B


def test_random_is_reproducible_from_seed():
    _, predictor, belief, probes = _toy()

    a = RandomSelector(seed=0)
    b = RandomSelector(seed=0)
    seq_a = [a.select(belief, probes, SENSOR, predictor).probe for _ in range(12)]
    seq_b = [b.select(belief, probes, SENSOR, predictor).probe for _ in range(12)]

    assert seq_a == seq_b
    assert all(p in probes for p in seq_a)
    sel = RandomSelector(seed=0).select(belief, probes, SENSOR, predictor)
    assert sel.rationale["criterion"] == "random"
    assert sel.rationale["entropy_before"] == pytest.approx(belief.entropy(), abs=1e-12)


def test_eig_rationale_matches_recomputed_entropy_drop():
    worlds, predictor, belief, probes = _toy()
    sel = ExpectedInfoGainSelector().select(belief, probes, SENSOR, predictor)

    h_before = belief.entropy()
    p = belief.posterior()
    preds = predictor(worlds, [sel.probe])[:, 0, :]
    expected_after = 0.0
    for i in range(len(worlds)):
        obs = _obs_from_vector(preds[i])
        posterior_i = belief.update(sel.probe, obs, SENSOR)
        expected_after += float(p[i]) * posterior_i.entropy()
    expected_info = h_before - expected_after

    assert sel.rationale["expected_info_bits"] == pytest.approx(expected_info, abs=1e-9)
    assert sel.rationale["expected_entropy_after"] == pytest.approx(expected_after, abs=1e-9)


def test_agreeing_probe_scores_zero_bits():
    _, predictor, belief, _ = _toy()
    sel = ExpectedInfoGainSelector().select(belief, [PROBE_A], SENSOR, predictor)
    assert sel.rationale["expected_info_bits"] == pytest.approx(0.0, abs=1e-12)
    assert sel.rationale["expected_entropy_after"] == pytest.approx(belief.entropy(), abs=1e-12)


def test_eig_never_exceeds_log2_n_worlds():
    _, predictor, belief, probes = _toy()
    sel = ExpectedInfoGainSelector().select(belief, probes, SENSOR, predictor)
    assert sel.rationale["expected_info_bits"] <= math.log2(len(belief.worlds)) + 1e-12


def test_rationales_are_json_serialisable_plain_floats():
    _, predictor, belief, probes = _toy()
    selectors = [
        (RandomSelector(seed=0), {"criterion", "entropy_before"}),
        (MaxDisagreementSelector(), {"criterion", "spread_x", "entropy_before"}),
        (
            ExpectedInfoGainSelector(),
            {"criterion", "expected_info_bits", "expected_entropy_after"},
        ),
    ]
    for selector, keys in selectors:
        sel = selector.select(belief, probes, SENSOR, predictor)
        assert set(sel.rationale) == keys
        for value in sel.rationale.values():
            if isinstance(value, float):
                assert type(value) is float
        json.dumps(sel.rationale)
