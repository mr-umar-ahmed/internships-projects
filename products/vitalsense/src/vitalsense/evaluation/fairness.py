"""Fairlearn equalized-odds auditing and post-processing mitigation for VitalSense."""

from __future__ import annotations

import os
from typing import Any

import numpy as np
from fairlearn.metrics import (
    MetricFrame,
    demographic_parity_difference,
    equalized_odds_difference,
    false_positive_rate,
    selection_rate,
    true_positive_rate,
)
from fairlearn.postprocessing import ThresholdOptimizer
from numpy.typing import ArrayLike, NDArray
from pydantic import BaseModel
from sklearn.metrics import accuracy_score


class FairlearnAuditReport(BaseModel):
    """Equalized-odds and selection-rate audit report computed via Fairlearn."""

    attribute_name: str
    overall_accuracy: float
    overall_selection_rate: float
    equalized_odds_difference: float
    demographic_parity_difference: float
    tpr_by_group: dict[str, float]
    fpr_by_group: dict[str, float]
    accuracy_by_group: dict[str, float]
    threshold_limit: float
    passes_equalized_odds: bool


class FairlearnMitigationReport(BaseModel):
    """Before/after comparison for Fairlearn equalized-odds mitigation."""

    method: str
    before: FairlearnAuditReport
    after: FairlearnAuditReport
    equalized_odds_reduction: float
    accuracy_delta: float


def _to_group_dict(series: Any) -> dict[str, float]:
    return {str(k): round(float(v), 4) for k, v in series.items()}


def audit_fairlearn_classifier(
    y_true: ArrayLike,
    y_pred_or_prob: ArrayLike,
    sensitive_features: ArrayLike,
    *,
    attribute_name: str = "group",
    threshold: float = 0.5,
    max_eo_gap: float = 0.12,
    is_binary_preds: bool = False,
) -> FairlearnAuditReport:
    """Audit binary classifier predictions across demographic slices with Fairlearn."""
    targets = np.asarray(y_true, dtype=int).reshape(-1)
    raw = np.asarray(y_pred_or_prob, dtype=float).reshape(-1)
    preds = raw.astype(int) if is_binary_preds else (raw >= threshold).astype(int)
    sens = np.asarray(sensitive_features).astype(str).reshape(-1)

    frame = MetricFrame(
        metrics={
            "accuracy": accuracy_score,
            "selection_rate": selection_rate,
            "tpr": true_positive_rate,
            "fpr": false_positive_rate,
        },
        y_true=targets,
        y_pred=preds,
        sensitive_features=sens,
    )
    eo_diff = float(equalized_odds_difference(targets, preds, sensitive_features=sens))
    dp_diff = float(demographic_parity_difference(targets, preds, sensitive_features=sens))
    by_group = frame.by_group

    return FairlearnAuditReport(
        attribute_name=attribute_name,
        overall_accuracy=round(float(frame.overall["accuracy"]), 4),
        overall_selection_rate=round(float(frame.overall["selection_rate"]), 4),
        equalized_odds_difference=round(eo_diff, 4),
        demographic_parity_difference=round(dp_diff, 4),
        tpr_by_group=_to_group_dict(by_group["tpr"]),
        fpr_by_group=_to_group_dict(by_group["fpr"]),
        accuracy_by_group=_to_group_dict(by_group["accuracy"]),
        threshold_limit=max_eo_gap,
        passes_equalized_odds=eo_diff <= max_eo_gap,
    )


def mitigate_equalized_odds(
    estimator: Any,
    x_train: NDArray[np.float64],
    y_train: ArrayLike,
    sensitive_train: ArrayLike,
    x_test: NDArray[np.float64],
    y_test: ArrayLike,
    sensitive_test: ArrayLike,
    *,
    attribute_name: str = "group",
    max_eo_gap: float = 0.12,
    prefit: bool = False,
    seed: int = 42,
) -> FairlearnMitigationReport:
    """Apply Fairlearn ThresholdOptimizer to reduce equalized odds disparities."""
    y_tr = np.asarray(y_train, dtype=int).reshape(-1)
    y_te = np.asarray(y_test, dtype=int).reshape(-1)
    s_tr = np.asarray(sensitive_train).astype(str).reshape(-1)
    s_te = np.asarray(sensitive_test).astype(str).reshape(-1)

    if not prefit:
        estimator.fit(x_train, y_tr)

    raw_probs_before = estimator.predict_proba(x_test)[:, 1]
    before_report = audit_fairlearn_classifier(
        y_te,
        raw_probs_before,
        s_te,
        attribute_name=attribute_name,
        max_eo_gap=max_eo_gap,
    )

    # TODO(umar): Experiment with in-processing ExponentiatedGradient(EqualizedOdds())
    # vs post-processing ThresholdOptimizer depending on deployment calibration constraints.
    # Set USE_REFERENCE_FAIRNESS_MITIGATION=0 when plugging in custom reweighting.
    objective_mode = (
        "balanced_accuracy_score"
        if os.getenv("USE_REFERENCE_FAIRNESS_MITIGATION", "1") == "1"
        else "accuracy_score"
    )
    postproc = ThresholdOptimizer(
        estimator=estimator,
        constraints="equalized_odds",
        objective=objective_mode,
        prefit=True,
        predict_method="predict_proba",
        grid_size=200,
    )
    postproc.fit(x_train, y_tr, sensitive_features=s_tr)
    preds_after = postproc.predict(x_test, sensitive_features=s_te, random_state=seed)
    after_report = audit_fairlearn_classifier(
        y_te,
        preds_after,
        s_te,
        attribute_name=attribute_name,
        max_eo_gap=max_eo_gap,
        is_binary_preds=True,
    )

    return FairlearnMitigationReport(
        method=f"ThresholdOptimizer(equalized_odds, {objective_mode})",
        before=before_report,
        after=after_report,
        equalized_odds_reduction=round(
            before_report.equalized_odds_difference - after_report.equalized_odds_difference,
            4,
        ),
        accuracy_delta=round(
            after_report.overall_accuracy - before_report.overall_accuracy,
            4,
        ),
    )
