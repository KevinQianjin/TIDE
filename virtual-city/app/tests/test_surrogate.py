"""R-17 acceptance tests for the learned MLP surrogate."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from bbx.contracts import Feature, Probe, ProbeSpace, WorldSpec
from bbx.family import enumerate_family
from bbx.surrogate import (
    FEATURE_DIM,
    SurrogatePredictor,
    default_surrogate,
    encode_probes,
    encode_worlds,
    train_surrogate,
)


def test_feature_encoding_and_default_model_shape():
    worlds = [
        WorldSpec((Feature("peg", 1, 0.45), Feature("wall", 4, 0.9), Feature("friction", 9, 0.35))),
        WorldSpec((Feature("peg", 10, 0.45), Feature("wall", 0, 0.9), Feature("friction", 3, 0.35))),
    ]
    probes = ProbeSpace().probes()[:3]
    assert encode_worlds(worlds).shape == (2, 39)
    assert encode_probes(probes).shape == (3, 6)
    predictor = default_surrogate()
    assert isinstance(predictor, SurrogatePredictor)
    grid = predictor(worlds, probes)
    assert grid.shape == (2, 3, 3)
    assert np.all(np.isfinite(grid))
    assert predictor.metadata["n_samples"] >= 50_000
    assert predictor.metadata["hidden"]
    assert predictor.hidden == tuple(predictor.metadata["hidden"])
    assert predictor.metadata["verdict"] in {"winning", "losing"}
    assert predictor.metadata["accuracy_ok"] == (
        all(a <= b for a, b in zip(
            predictor.metadata["prediction_rmse"],
            predictor.metadata["accuracy_threshold"],
        ))
    )
    assert predictor.metadata["speedup"] > 0.0


def test_surrogate_training_requires_50k_samples():
    with pytest.raises(ValueError, match="50,000"):
        train_surrogate(1000)


def test_surrogate_weights_roundtrip(tmp_path):
    predictor = default_surrogate()
    path = tmp_path / "weights.npz"
    predictor.save(path)
    loaded = SurrogatePredictor.load(path)
    probes = ProbeSpace().probes()[:2]
    worlds = enumerate_family()[:2]
    np.testing.assert_allclose(loaded(worlds, probes), predictor(worlds, probes))
    assert loaded.metadata == predictor.metadata


def test_surrogate_row_present_in_generated_results():
    text = (Path(__file__).resolve().parents[1] / "docs" / "RESULTS.md").read_text(encoding="utf8")
    assert "## surrogate" in text
    assert "| surrogate |" in text
    assert "verdict" in text
