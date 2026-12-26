"""R-18 acceptance tests for the amortised posterior."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from bbx.amortized import AmortizedPosterior, default_amortized


def test_default_amortized_posterior_is_normalised_and_trained():
    model = default_amortized()
    assert isinstance(model, AmortizedPosterior)
    assert model.metadata["n_episodes"] >= 1000
    history = np.zeros((model.metadata["budget"], 3))
    weights = model.posterior(history)
    assert weights.shape == (1320,)
    assert weights.sum() == np.float64(1.0) or abs(float(weights.sum()) - 1.0) < 1e-12
    assert np.all(weights >= 0.0)
    assert model.metadata["verdict"] in {"winning", "losing"}


def test_amortized_weights_roundtrip(tmp_path):
    model = default_amortized()
    path = tmp_path / "amortized.npz"
    model.save(path)
    loaded = AmortizedPosterior.load(path)
    history = np.ones((model.metadata["budget"], 3))
    np.testing.assert_allclose(loaded.posterior(history), model.posterior(history))
    assert loaded.metadata == model.metadata


def test_amortized_comparison_appears_in_results():
    text = (Path(__file__).resolve().parents[1] / "docs" / "RESULTS.md").read_text(encoding="utf8")
    assert "## amortised posterior" in text
    assert "| ExactBelief |" in text
    assert "| Amortised |" in text
    assert "verdict" in text.lower()
