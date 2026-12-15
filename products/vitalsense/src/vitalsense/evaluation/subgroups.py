"""Subgroup performance metrics and disparity gap reporting."""

from __future__ import annotations

import numpy as np
import pandas as pd
from numpy.typing import ArrayLike
from pydantic import BaseModel
from sklearn.metrics import accuracy_score, brier_score_loss, recall_score, roc_auc_score


class SubgroupMetrics(BaseModel):
    """Evaluation metrics for one demographic or regional slice."""

    group_col: str
    group_value: str
    count: int
    positive_rate: float
    accuracy: float
    sensitivity: float
    specificity: float
    roc_auc: float | None
    brier_score: float


class SubgroupAuditReport(BaseModel):
    """Per-group metrics plus worst-vs-best disparity gaps."""

    slices: list[SubgroupMetrics]
    max_roc_auc_gap: float | None
    max_sensitivity_gap: float


def add_age_bands(df: pd.DataFrame, *, age_col: str = "age") -> pd.DataFrame:
    """Assign standardized clinical age bands for subgroup auditing."""
    out = df.copy()
    ages = pd.to_numeric(out[age_col], errors="coerce")
    out["age_band"] = pd.cut(
        ages,
        bins=[0, 35, 50, 65, 130],
        labels=["<35", "35-50", "50-65", "65+"],
        include_lowest=True,
    ).astype(str)
    return out


def evaluate_subgroups(
    df: pd.DataFrame,
    y_true: ArrayLike,
    y_prob: ArrayLike,
    *,
    group_cols: list[str],
    threshold: float = 0.5,
) -> SubgroupAuditReport:
    """Compute sensitivity, specificity, AUROC, and Brier score across subgroup slices."""
    targets = np.asarray(y_true, dtype=int).reshape(-1)
    probs = np.asarray(y_prob, dtype=float).reshape(-1)
    preds = (probs >= threshold).astype(int)

    slices: list[SubgroupMetrics] = []
    for col in group_cols:
        if col not in df.columns:
            continue
        series = df[col].astype(str)
        for val in sorted(series.unique()):
            mask = (series == val).to_numpy()
            if mask.sum() == 0:
                continue
            y_sub = targets[mask]
            p_sub = probs[mask]
            pred_sub = preds[mask]

            sens = float(recall_score(y_sub, pred_sub, pos_label=1, zero_division=0))
            spec = float(recall_score(y_sub, pred_sub, pos_label=0, zero_division=0))
            auc = float(roc_auc_score(y_sub, p_sub)) if len(np.unique(y_sub)) == 2 else None
            brier = float(brier_score_loss(y_sub, np.clip(p_sub, 0.0, 1.0)))
            slices.append(
                SubgroupMetrics(
                    group_col=col,
                    group_value=val,
                    count=int(mask.sum()),
                    positive_rate=round(float(y_sub.mean()), 4),
                    accuracy=round(float(accuracy_score(y_sub, pred_sub)), 4),
                    sensitivity=round(sens, 4),
                    specificity=round(spec, 4),
                    roc_auc=round(auc, 4) if auc is not None else None,
                    brier_score=round(brier, 4),
                )
            )

    aucs = [s.roc_auc for s in slices if s.roc_auc is not None]
    sens_vals = [s.sensitivity for s in slices]
    return SubgroupAuditReport(
        slices=slices,
        max_roc_auc_gap=round(max(aucs) - min(aucs), 4) if len(aucs) >= 2 else None,
        max_sensitivity_gap=(
            round(max(sens_vals) - min(sens_vals), 4) if len(sens_vals) >= 2 else 0.0
        ),
    )
