"""Tests for calibration metrics, reliability curves, Platt scaling, and Isotonic Regression."""

from __future__ import annotations

import numpy as np
import pytest

from platform_core.explain import ProbabilityCalibrator, compute_calibration_metrics


def test_compute_calibration_metrics_and_bounds() -> None:
    y = np.array([0, 0, 0, 1, 1, 1])
    p = np.array([0.05, 0.1, 0.2, 0.8, 0.9, 0.95])
    metrics = compute_calibration_metrics(y, p, n_bins=5)
    assert 0.0 <= metrics.brier_score < 0.05
    assert 0.0 <= metrics.ece <= 0.2
    assert sum(metrics.bin_counts) == 6
    assert len(metrics.bin_edges) == 6

    with pytest.raises(ValueError, match="n_bins"):
        compute_calibration_metrics(y, p, n_bins=1)
    with pytest.raises(ValueError, match="non-empty"):
        compute_calibration_metrics(y[:2], p, n_bins=5)


def test_platt_and_isotonic_calibrators_reduce_ece() -> None:
    rng = np.random.default_rng(42)
    n = 400
    # Deliberately overconfident probabilities around 0.5 boundary
    raw_scores = rng.normal(0.0, 1.0, size=n)
    true_probs = 1.0 / (1.0 + np.exp(-raw_scores))
    y = rng.binomial(1, true_probs)
    overconfident_probs = 1.0 / (1.0 + np.exp(-4.0 * raw_scores))

    cal_p, test_p = overconfident_probs[:200], overconfident_probs[200:]
    cal_y, test_y = y[:200], y[200:]

    raw_metrics = compute_calibration_metrics(test_y, test_p, n_bins=10)

    for method in ("platt", "isotonic"):
        calibrator = ProbabilityCalibrator(method=method).fit(cal_p, cal_y)  # type: ignore[arg-type]
        calibrated_test = calibrator.predict_proba(test_p)
        cal_metrics = compute_calibration_metrics(test_y, calibrated_test, n_bins=10)
        assert cal_metrics.ece < raw_metrics.ece
        assert cal_metrics.brier_score < raw_metrics.brier_score

    with pytest.raises(ValueError, match="method"):
        ProbabilityCalibrator(method="invalid")  # type: ignore[arg-type]
    with pytest.raises(RuntimeError, match="fitted"):
        ProbabilityCalibrator("platt").predict_proba(test_p)
