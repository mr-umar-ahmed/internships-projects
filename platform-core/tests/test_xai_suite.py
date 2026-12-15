"""CI tests for SHAP, LIME, Integrated Gradients, DiCE counterfactuals, and faithfulness."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
import torch
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression

from platform_core.explain import (
    compute_faithfulness_curves,
    compute_integrated_gradients,
    compute_lime_explanation,
    compute_shap_explanations,
    generate_actionable_counterfactuals,
)


def _make_synthetic_clinical_data(seed: int = 42) -> tuple[pd.DataFrame, list[str]]:
    rng = np.random.default_rng(seed)
    n = 150
    age = rng.integers(25, 75, size=n).astype(float)
    sex = rng.integers(0, 2, size=n).astype(float)
    glucose = rng.normal(130.0, 35.0, size=n).clip(70.0, 280.0)
    bmi = rng.normal(27.0, 5.0, size=n).clip(17.0, 45.0)
    sbp = rng.normal(128.0, 18.0, size=n).clip(90.0, 200.0)

    logit = 0.04 * (glucose - 125.0) + 0.12 * (bmi - 26.0) + 0.03 * (sbp - 125.0)
    y = (logit + rng.normal(0.0, 0.35, size=n) > 0.2).astype(int)

    df = pd.DataFrame(
        {
            "age": age,
            "sex": sex,
            "glucose": glucose,
            "bmi": bmi,
            "sbp": sbp,
            "target": y,
        }
    )
    return df, ["age", "sex", "glucose", "bmi", "sbp"]


def test_shap_and_faithfulness_curves_in_ci() -> None:
    df, cols = _make_synthetic_clinical_data(seed=42)
    x = df[cols].to_numpy()
    y = df["target"].to_numpy()

    rf = RandomForestClassifier(n_estimators=40, max_depth=5, random_state=42).fit(x[:120], y[:120])
    locals_rf, globals_rf = compute_shap_explanations(rf, x[:40], x[120:125], cols)
    assert len(locals_rf) == 5
    assert globals_rf[0].feature in {"glucose", "bmi", "sbp"}

    # Verify KernelExplainer path on LogisticRegression too
    lr = LogisticRegression(max_iter=500).fit(x[:120], y[:120])
    locals_lr, _ = compute_shap_explanations(lr, x[:25], x[120:122], cols, max_background=25)
    assert len(locals_lr) == 2

    # Pick a positive high-risk test row and verify deletion/insertion faithfulness beats random
    probs_test = rf.predict_proba(x[120:])[:, 1]
    pos_offset = int(np.argmax(probs_test))
    x_high = x[120 + pos_offset]
    local_high, _ = compute_shap_explanations(rf, x[:40], x_high.reshape(1, -1), cols)
    attr_map = {a.feature: a.attribution for a in local_high[0].attributions}
    attr_vec = np.array([attr_map[c] for c in cols])
    baseline = x[:120].mean(axis=0)

    report = compute_faithfulness_curves(
        lambda arr: rf.predict_proba(arr)[:, 1],
        x_high,
        baseline,
        attr_vec,
        seed=42,
    )
    assert report.passes_faithfulness is True
    assert len(report.deletion_curve) == len(cols) + 1
    assert len(report.insertion_curve) == len(cols) + 1


def test_lime_and_integrated_gradients() -> None:
    df, cols = _make_synthetic_clinical_data(seed=7)
    x = df[cols].to_numpy()
    y = df["target"].to_numpy()
    lr = LogisticRegression(max_iter=500).fit(x, y)

    lime_exp = compute_lime_explanation(
        lr.predict_proba,
        x,
        x[0],
        cols,
        num_features=5,
        num_samples=200,
    )
    assert lime_exp.method == "lime"
    assert len(lime_exp.attributions) == len(cols)

    # PyTorch linear-plus-activation differentiable model for Integrated Gradients
    torch_model = torch.nn.Sequential(
        torch.nn.Linear(len(cols), 16),
        torch.nn.GELU(),
        torch.nn.Linear(16, 1),
        torch.nn.Sigmoid(),
    )
    ig_exp = compute_integrated_gradients(
        lambda t: torch_model(t),
        torch.tensor(x[0], dtype=torch.float32),
        cols,
        n_steps=16,
    )
    assert ig_exp.method == "integrated_gradients"
    assert len(ig_exp.attributions) == len(cols)


def test_actionable_counterfactuals_preserve_immutable_features() -> None:
    df, cols = _make_synthetic_clinical_data(seed=11)
    x = df[cols]
    y = df["target"]
    lr = LogisticRegression(max_iter=500).fit(x, y)

    # Select a high-risk profile with elevated glucose & bmi
    high_risk_row = pd.DataFrame(
        [{"age": 62.0, "sex": 1.0, "glucose": 220.0, "bmi": 36.0, "sbp": 165.0}]
    )
    cfs = generate_actionable_counterfactuals(
        model=lr,
        train_df=df,
        query_row=high_risk_row,
        feature_cols=cols,
        target_col="target",
        actionable_features=["glucose", "bmi", "sbp"],
        permitted_ranges={"glucose": [80.0, 220.0], "bmi": [18.5, 40.0], "sbp": [100.0, 180.0]},
        desired_class=0,
        total_cfs=2,
    )
    assert len(cfs) >= 1
    for cf in cfs:
        assert cf.immutable_respected is True
        changed_names = {c.feature for c in cf.changes}
        assert "age" not in changed_names
        assert "sex" not in changed_names

    with pytest.raises(ValueError, match="actionable_features"):
        generate_actionable_counterfactuals(
            model=lr,
            train_df=df,
            query_row=high_risk_row,
            feature_cols=cols,
            target_col="target",
            actionable_features=[],
        )
