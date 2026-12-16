"""Tests for Opacus DP-SGD training and privacy budget accounting."""

from __future__ import annotations

import numpy as np
from sklearn.datasets import make_classification

from platform_core.privacy import (
    DPTrainingConfig,
    extract_model_ndarrays,
    load_model_ndarrays,
    train_centralized_torch_baseline,
    train_dp_sgd_classifier,
)


def test_dp_sgd_vs_centralized_privacy_accounting() -> None:
    x, y = make_classification(
        n_samples=260,
        n_features=8,
        n_informative=5,
        n_redundant=1,
        random_state=42,
    )
    x = x.astype(np.float32)
    y = y.astype(np.int64)
    x_tr, y_tr = x[:200], y[:200]
    x_te, y_te = x[200:], y[200:]

    cfg = DPTrainingConfig(epochs=3, batch_size=32, learning_rate=0.08, noise_multiplier=1.2)
    base_model, base_res = train_centralized_torch_baseline(x_tr, y_tr, x_te, y_te, config=cfg)
    dp_model, dp_res = train_dp_sgd_classifier(x_tr, y_tr, x_te, y_te, config=cfg, dp_enabled=True)

    assert not base_res.dp_enabled
    assert base_res.epsilon is None
    assert base_res.roc_auc > 0.65

    assert dp_res.dp_enabled
    assert dp_res.epsilon is not None and 0.0 < dp_res.epsilon < 15.0
    assert dp_res.delta == 1e-5
    assert dp_res.steps_taken > 0
    assert dp_res.roc_auc > 0.60

    weights = extract_model_ndarrays(dp_model)
    load_model_ndarrays(base_model, weights)
    reloaded = extract_model_ndarrays(base_model)
    assert all(np.allclose(a, b) for a, b in zip(weights, reloaded, strict=True))
