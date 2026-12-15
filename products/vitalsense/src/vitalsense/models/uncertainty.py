"""Uncertainty quantification (MC-Dropout, deep ensembles) and conformal clinical deferral."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import torch
import torch.nn as nn
from pydantic import BaseModel

DEFERRAL_MESSAGE = "Low confidence — refer to clinician"


class ConformalDecision(BaseModel):
    """Per-sample prediction with conformal set and clinician deferral decision."""

    probability: float
    uncertainty_std: float
    prediction_set: list[int]
    defer_to_clinician: bool
    message: str


class ConformalAuditSummary(BaseModel):
    """Aggregate coverage and deferral rate across an evaluation cohort."""

    target_coverage: float
    empirical_coverage: float
    deferral_rate: float
    singleton_accuracy: float


def _enable_dropout_only(module: nn.Module) -> None:
    if isinstance(module, nn.Dropout):
        module.train()


def mc_dropout_predict(
    model: nn.Module,
    x_tab: torch.Tensor,
    x_seq: torch.Tensor,
    *,
    n_samples: int = 20,
) -> tuple[np.ndarray, np.ndarray]:
    """Run stochastic forward passes with dropout active to estimate epistemic uncertainty."""
    if n_samples < 2:
        raise ValueError("n_samples must be >= 2 for MC-Dropout variance")
    model.eval()
    model.apply(_enable_dropout_only)

    draws: list[np.ndarray] = []
    with torch.no_grad():
        for _ in range(n_samples):
            probs = torch.sigmoid(model(x_tab, x_seq)).cpu().numpy()
            draws.append(probs)

    model.eval()
    stacked = np.stack(draws, axis=0)
    return stacked.mean(axis=0), stacked.std(axis=0)


class DeepEnsemblePredictor:
    """Aggregate multiple independently seeded MultiTaskRiskNet members."""

    def __init__(self, models: Sequence[nn.Module]) -> None:
        if not models:
            raise ValueError("DeepEnsemblePredictor requires at least 1 model")
        self.models = list(models)

    def predict_proba_with_uncertainty(
        self,
        x_tab: torch.Tensor,
        x_seq: torch.Tensor,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Return `(mean_probs, std_probs)` across ensemble members."""
        member_probs: list[np.ndarray] = []
        with torch.no_grad():
            for model in self.models:
                model.eval()
                member_probs.append(torch.sigmoid(model(x_tab, x_seq)).cpu().numpy())
        stacked = np.stack(member_probs, axis=0)
        return stacked.mean(axis=0), stacked.std(axis=0)


class SplitConformalClassifier:
    """Binary split conformal classifier with explicit clinician deferral on ambiguity."""

    def __init__(self, *, alpha: float = 0.10, std_threshold: float = 0.15) -> None:
        if not (0.0 < alpha < 0.5):
            raise ValueError("alpha must lie in (0.0, 0.5)")
        self.alpha = alpha
        self.std_threshold = std_threshold
        self.q_hat: float | None = None

    def fit(self, cal_probs: np.ndarray, cal_targets: np.ndarray) -> SplitConformalClassifier:
        """Calibrate conformal threshold q_hat on held-out calibration probabilities."""
        p1 = np.clip(np.asarray(cal_probs, dtype=float).reshape(-1), 1e-7, 1.0 - 1e-7)
        y = np.asarray(cal_targets, dtype=int).reshape(-1)
        if len(p1) == 0 or len(p1) != len(y):
            raise ValueError("cal_probs and cal_targets must be non-empty and match in length")

        # Nonconformity score s_i = 1 - P(Y = y_i | X_i)
        true_class_probs = np.where(y == 1, p1, 1.0 - p1)
        scores = 1.0 - true_class_probs
        n = len(scores)
        q_level = min(1.0, float(np.ceil((n + 1) * (1.0 - self.alpha)) / n))
        self.q_hat = float(np.quantile(scores, q_level, method="higher"))
        return self

    def predict_decisions(
        self,
        probs: np.ndarray,
        uncertainty_stds: np.ndarray | None = None,
    ) -> list[ConformalDecision]:
        """Produce conformal prediction sets and defer whenever uncertain or ambiguous."""
        if self.q_hat is None:
            raise RuntimeError("SplitConformalClassifier must be fitted before predict_decisions")
        p1 = np.clip(np.asarray(probs, dtype=float).reshape(-1), 1e-7, 1.0 - 1e-7)
        stds = (
            np.zeros_like(p1)
            if uncertainty_stds is None
            else np.asarray(uncertainty_stds, dtype=float).reshape(-1)
        )

        decisions: list[ConformalDecision] = []
        for prob, std in zip(p1, stds, strict=True):
            pred_set: list[int] = []
            if (1.0 - (1.0 - prob)) <= self.q_hat:
                pred_set.append(0)
            if (1.0 - prob) <= self.q_hat:
                pred_set.append(1)

            defer = len(pred_set) != 1 or float(std) > self.std_threshold
            msg = DEFERRAL_MESSAGE if defer else f"Confident prediction: class={pred_set[0]}"
            decisions.append(
                ConformalDecision(
                    probability=round(float(prob), 4),
                    uncertainty_std=round(float(std), 4),
                    prediction_set=pred_set,
                    defer_to_clinician=defer,
                    message=msg,
                )
            )
        return decisions

    def evaluate(
        self,
        y_test: np.ndarray,
        decisions: list[ConformalDecision],
    ) -> ConformalAuditSummary:
        """Verify empirical conformal coverage, deferral rate, and non-deferred accuracy."""
        y = np.asarray(y_test, dtype=int).reshape(-1)
        covered = [int(y[i]) in d.prediction_set for i, d in enumerate(decisions)]
        deferred = [d.defer_to_clinician for d in decisions]

        confident_indices = [i for i, d in enumerate(decisions) if not d.defer_to_clinician]
        if confident_indices:
            acc = float(
                np.mean([int(decisions[i].prediction_set[0] == y[i]) for i in confident_indices])
            )
        else:
            acc = 0.0

        return ConformalAuditSummary(
            target_coverage=round(1.0 - self.alpha, 4),
            empirical_coverage=round(float(np.mean(covered)), 4),
            deferral_rate=round(float(np.mean(deferred)), 4),
            singleton_accuracy=round(acc, 4),
        )
