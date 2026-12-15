"""Probability calibration, reliability curves, Brier score, and ECE utilities."""

from __future__ import annotations

from typing import Any, Literal

import numpy as np
from numpy.typing import ArrayLike
from pydantic import BaseModel
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss


class CalibrationMetrics(BaseModel):
    """Summary calibration metrics and reliability diagram bins."""

    brier_score: float
    ece: float
    mce: float
    bin_edges: list[float]
    bin_confidences: list[float]
    bin_accuracies: list[float]
    bin_counts: list[int]


def _to_1d_probs(probs: ArrayLike) -> np.ndarray:
    arr = np.asarray(probs, dtype=float).reshape(-1)
    return np.clip(arr, 1e-7, 1.0 - 1e-7)


def compute_calibration_metrics(
    y_true: ArrayLike,
    y_prob: ArrayLike,
    *,
    n_bins: int = 10,
) -> CalibrationMetrics:
    """Compute Brier score, Expected Calibration Error (ECE), MCE, and reliability curve."""
    if n_bins < 2:
        raise ValueError("n_bins must be >= 2")
    targets = np.asarray(y_true, dtype=int).reshape(-1)
    probs = _to_1d_probs(y_prob)
    if len(targets) == 0 or len(targets) != len(probs):
        raise ValueError("y_true and y_prob must be non-empty arrays of identical length")

    brier = float(brier_score_loss(targets, probs))
    edges = np.linspace(0.0, 1.0, n_bins + 1)

    bin_confidences: list[float] = []
    bin_accuracies: list[float] = []
    bin_counts: list[int] = []
    ece = 0.0
    mce = 0.0
    total = len(targets)

    for idx in range(n_bins):
        low, high = edges[idx], edges[idx + 1]
        if idx == n_bins - 1:
            mask = (probs >= low) & (probs <= high)
        else:
            mask = (probs >= low) & (probs < high)
        count = int(mask.sum())
        bin_counts.append(count)
        if count == 0:
            bin_confidences.append(0.0)
            bin_accuracies.append(0.0)
            continue
        conf = float(probs[mask].mean())
        acc = float(targets[mask].mean())
        gap = abs(acc - conf)
        bin_confidences.append(round(conf, 6))
        bin_accuracies.append(round(acc, 6))
        ece += (count / total) * gap
        mce = max(mce, gap)

    return CalibrationMetrics(
        brier_score=round(brier, 6),
        ece=round(float(ece), 6),
        mce=round(float(mce), 6),
        bin_edges=[round(float(e), 4) for e in edges],
        bin_confidences=bin_confidences,
        bin_accuracies=bin_accuracies,
        bin_counts=bin_counts,
    )


class ProbabilityCalibrator:
    """Post-hoc binary probability calibrator using Platt scaling or Isotonic Regression."""

    def __init__(self, method: Literal["platt", "isotonic"] = "isotonic") -> None:
        if method not in {"platt", "isotonic"}:
            raise ValueError("method must be 'platt' or 'isotonic'")
        self.method = method
        self._model: Any = None

    def fit(self, cal_probs: ArrayLike, cal_targets: ArrayLike) -> ProbabilityCalibrator:
        """Fit calibration mapping strictly on a held-out calibration split."""
        probs = _to_1d_probs(cal_probs)
        targets = np.asarray(cal_targets, dtype=int).reshape(-1)
        if len(probs) != len(targets) or len(probs) == 0:
            raise ValueError("cal_probs and cal_targets must be non-empty and match in length")

        if self.method == "platt":
            logits = np.log(probs / (1.0 - probs)).reshape(-1, 1)
            lr = LogisticRegression(solver="lbfgs")
            lr.fit(logits, targets)
            self._model = lr
        else:
            iso = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip")
            iso.fit(probs, targets)
            self._model = iso
        return self

    def predict_proba(self, probs: ArrayLike) -> np.ndarray:
        """Transform uncalibrated probabilities into calibrated probabilities in [0, 1]."""
        if self._model is None:
            raise RuntimeError("ProbabilityCalibrator must be fitted before calling predict_proba")
        arr = _to_1d_probs(probs)
        if self.method == "platt":
            logits = np.log(arr / (1.0 - arr)).reshape(-1, 1)
            calibrated = np.asarray(self._model.predict_proba(logits)[:, 1], dtype=float)
        else:
            calibrated = np.asarray(self._model.predict(arr), dtype=float)
        return np.clip(calibrated, 1e-7, 1.0 - 1e-7)
