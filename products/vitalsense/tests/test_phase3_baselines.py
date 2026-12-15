"""Tests for Phase 3 VitalSense evaluation splits, subgroup metrics, imputation, and baselines."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from vitalsense.evaluation import (
    add_age_bands,
    evaluate_subgroups,
    external_cohort_split,
    patient_level_split,
    temporal_split,
)
from vitalsense.features import engineer_clinical_features
from vitalsense.models import (
    benchmark_imputation_strategies,
    build_numeric_imputer,
    build_tabular_model,
    train_and_evaluate_baseline,
)
from vitalsense.models.train_baselines import main as train_baselines_main
from vitalsense.models.train_baselines import run_baselines_benchmark


def test_patient_level_temporal_and_external_splits() -> None:
    rows = []
    for p_idx in range(30):
        target = p_idx % 2
        for visit in range(4):
            rows.append(
                {
                    "patient_id": f"P-{p_idx:03d}",
                    "visit_idx": visit,
                    "age": 30 + p_idx,
                    "target": target,
                }
            )
    df = pd.DataFrame(rows)

    p_splits = patient_level_split(df, patient_col="patient_id", target_col="target", seed=42)
    tr_ids = set(p_splits.train_df["patient_id"])
    cal_ids = set(p_splits.cal_df["patient_id"])
    te_ids = set(p_splits.test_df["patient_id"])
    assert tr_ids.isdisjoint(cal_ids)
    assert tr_ids.isdisjoint(te_ids)
    assert cal_ids.isdisjoint(te_ids)

    t_splits = temporal_split(df, time_col="visit_idx")
    assert t_splits.train_df["visit_idx"].max() <= t_splits.cal_df["visit_idx"].min()
    assert t_splits.cal_df["visit_idx"].max() <= t_splits.test_df["visit_idx"].min()

    ext_splits = external_cohort_split(df.iloc[:80], df.iloc[80:], target_col="target")
    assert len(ext_splits.test_df) == 40


def test_clinical_features_and_zero_imputation_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    pima = pd.DataFrame([{"Glucose": 0.0, "BMI": 30.0, "BloodPressure": 0.0}])
    feats = engineer_clinical_features(pima, task="pima_diabetes")
    assert pd.isna(feats.loc[0, "Glucose"])
    assert pd.isna(feats.loc[0, "BloodPressure"])
    assert "glucose_bmi_index" in feats.columns

    monkeypatch.setenv("USE_REFERENCE_FEATURES", "0")
    raw_only = engineer_clinical_features(
        pd.DataFrame([{"Glucose": 120.0, "BMI": 28.0}]),
        task="pima_diabetes",
    )
    assert "glucose_bmi_index" not in raw_only.columns


def test_imputation_benchmark_and_guards() -> None:
    rng = np.random.default_rng(7)
    n = 120
    x1 = rng.normal(0, 1, size=n)
    x2 = rng.normal(0, 1, size=n)
    y = (x1 + 0.5 * x2 > 0).astype(int)
    df = pd.DataFrame({"f1": x1, "f2": x2, "target": y})
    df.loc[:15, "f1"] = np.nan

    res = benchmark_imputation_strategies(
        df.iloc[:80],
        df.iloc[80:],
        feature_cols=["f1", "f2"],
        target_col="target",
    )
    assert [r.strategy for r in res] == ["median", "median_indicator", "mice"]
    assert all(0.0 <= r.roc_auc <= 1.0 for r in res)

    with pytest.raises(ValueError, match="Unsupported imputation"):
        build_numeric_imputer("unknown")  # type: ignore[arg-type]


def test_all_four_tabular_models_and_subgroups() -> None:
    rng = np.random.default_rng(42)
    n = 160
    age = rng.integers(25, 78, size=n)
    sex = rng.choice(["female", "male"], size=n)
    f1 = rng.normal(size=n) + (age - 45) * 0.03
    f2 = rng.normal(size=n)
    y = (f1 + 0.6 * f2 > 0.1).astype(int)
    df = add_age_bands(
        pd.DataFrame(
            {
                "patient_id": [f"PAT-{i}" for i in range(n)],
                "age": age,
                "sex": sex,
                "f1": f1,
                "f2": f2,
                "target": y,
            }
        ),
        age_col="age",
    )
    splits = patient_level_split(df, patient_col="patient_id", target_col="target", seed=42)

    for family in ("logistic_regression", "xgboost", "lightgbm", "catboost"):
        res, _, _ = train_and_evaluate_baseline(
            dataset_name="synthetic_unit",
            split_type="patient_level",
            splits=splits,
            feature_cols=["age", "f1", "f2"],
            target_col="target",
            model_family=family,  # type: ignore[arg-type]
            subgroup_cols=["age_band", "sex"],
            seed=42,
        )
        assert 0.5 <= res.roc_auc <= 1.0
        assert res.max_sensitivity_gap >= 0.0

    with pytest.raises(ValueError, match="Unsupported model"):
        build_tabular_model("random_unknown")  # type: ignore[arg-type]

    sub = evaluate_subgroups(df, y, np.clip(0.5 + 0.2 * f1, 0.01, 0.99), group_cols=["sex"])
    assert len(sub.slices) == 2


def test_run_baselines_benchmark_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    payload = run_baselines_benchmark(
        output_dir=tmp_path,
        overrides=["model_families=[logistic_regression,lightgbm]"],
    )
    assert len(payload["runs"]) == 6
    assert (tmp_path / "baselines_benchmark.json").exists()
    assert (tmp_path / "baselines_benchmark.csv").exists()

    monkeypatch.setattr(sys, "argv", ["train_baselines", "--output-dir", str(tmp_path)])
    assert train_baselines_main() == 0
