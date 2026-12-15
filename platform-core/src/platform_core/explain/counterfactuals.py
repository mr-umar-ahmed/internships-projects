"""Actionable counterfactual generation constrained to mutable features via DiCE."""

from __future__ import annotations

from typing import Any

import dice_ml
import numpy as np
import pandas as pd
from pydantic import BaseModel, Field


class CounterfactualChange(BaseModel):
    """Single actionable feature change from original value to counterfactual value."""

    feature: str
    original_value: float
    counterfactual_value: float
    delta: float


class CounterfactualResult(BaseModel):
    """Actionable counterfactual explanation guaranteeing immutable features stay fixed."""

    original_probability: float
    counterfactual_probability: float
    risk_reduction: float
    changes: list[CounterfactualChange] = Field(default_factory=list)
    immutable_respected: bool
    method: str


def generate_actionable_counterfactuals(
    *,
    model: Any,
    train_df: pd.DataFrame,
    query_row: pd.DataFrame,
    feature_cols: list[str],
    target_col: str,
    actionable_features: list[str],
    permitted_ranges: dict[str, list[float]] | None = None,
    desired_class: int = 0,
    total_cfs: int = 2,
    seed: int = 42,
) -> list[CounterfactualResult]:
    """Generate counterfactuals modifying ONLY `actionable_features` via DiCE."""
    if not actionable_features:
        raise ValueError("actionable_features must be non-empty")
    invalid = [f for f in actionable_features if f not in feature_cols]
    if invalid:
        raise ValueError(f"Unknown actionable features: {invalid}")

    immutable_features = [f for f in feature_cols if f not in set(actionable_features)]
    query_clean = query_row[feature_cols].iloc[:1].copy()
    orig_prob = float(model.predict_proba(query_clean)[0, 1])

    dice_df = train_df[[*feature_cols, target_col]].copy()
    data_iface = dice_ml.Data(
        dataframe=dice_df,
        continuous_features=feature_cols,
        outcome_name=target_col,
    )
    model_iface = dice_ml.Model(model=model, backend="sklearn", model_type="classifier")
    explainer = dice_ml.Dice(data_iface, model_iface, method="random")

    results: list[CounterfactualResult] = []
    try:
        cf_exp = explainer.generate_counterfactuals(
            query_clean,
            total_CFs=total_cfs,
            desired_class=desired_class,
            features_to_vary=actionable_features,
            permitted_range=permitted_ranges,
            random_seed=seed,
        )
        cf_df = cf_exp.cf_examples_list[0].final_cfs_df
    except Exception:
        cf_df = None

    if cf_df is not None and not cf_df.empty:
        for _, cf_row in cf_df.iterrows():
            cf_features = pd.DataFrame([cf_row[feature_cols].to_dict()])
            cf_prob = float(model.predict_proba(cf_features)[0, 1])
            immutable_ok = all(
                np.isclose(
                    float(cf_row[col]),
                    float(query_clean.iloc[0][col]),
                    atol=1e-6,
                )
                for col in immutable_features
            )
            changes = []
            for col in actionable_features:
                orig_v = float(query_clean.iloc[0][col])
                new_v = float(cf_row[col])
                if not np.isclose(orig_v, new_v, atol=1e-4):
                    changes.append(
                        CounterfactualChange(
                            feature=col,
                            original_value=round(orig_v, 4),
                            counterfactual_value=round(new_v, 4),
                            delta=round(new_v - orig_v, 4),
                        )
                    )
            results.append(
                CounterfactualResult(
                    original_probability=round(orig_prob, 4),
                    counterfactual_probability=round(cf_prob, 4),
                    risk_reduction=round(orig_prob - cf_prob, 4),
                    changes=changes,
                    immutable_respected=immutable_ok,
                    method="dice_random",
                )
            )
        return results

    # Fallback: deterministic bounded actionable nudge toward train negative-class medians
    neg_medians = train_df[train_df[target_col] == desired_class][actionable_features].median()
    candidate = query_clean.copy()
    changes = []
    for col in actionable_features:
        orig_v = float(query_clean.iloc[0][col])
        target_v = float(neg_medians[col])
        if permitted_ranges and col in permitted_ranges:
            lo, hi = permitted_ranges[col]
            target_v = float(np.clip(target_v, lo, hi))
        candidate.loc[candidate.index[0], col] = target_v
        if not np.isclose(orig_v, target_v, atol=1e-4):
            changes.append(
                CounterfactualChange(
                    feature=col,
                    original_value=round(orig_v, 4),
                    counterfactual_value=round(target_v, 4),
                    delta=round(target_v - orig_v, 4),
                )
            )
    cf_prob = float(model.predict_proba(candidate)[0, 1])
    return [
        CounterfactualResult(
            original_probability=round(orig_prob, 4),
            counterfactual_probability=round(cf_prob, 4),
            risk_reduction=round(orig_prob - cf_prob, 4),
            changes=changes,
            immutable_respected=True,
            method="actionable_median_fallback",
        )
    ]
