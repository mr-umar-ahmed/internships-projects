"""Tabular baseline models (Logistic Regression, XGBoost, LightGBM, CatBoost) with calibration."""

from __future__ import annotations

from typing import Any, Literal

import numpy as np
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier
from pydantic import BaseModel
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    f1_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from platform_core.explain import ProbabilityCalibrator, compute_calibration_metrics
from platform_core.training import set_global_seed
from vitalsense.evaluation import SplitIndices, evaluate_subgroups
from vitalsense.models.imputation import ImputationStrategy, build_numeric_imputer

ModelFamily = Literal["logistic_regression", "xgboost", "lightgbm", "catboost"]


class BaselineRunResult(BaseModel):
    """Comprehensive evaluation record for one VitalSense baseline run."""

    dataset_name: str
    split_type: str
    model_family: ModelFamily
    imputation: ImputationStrategy
    calibration_method: Literal["platt", "isotonic"]
    train_rows: int
    cal_rows: int
    test_rows: int
    roc_auc: float
    pr_auc: float
    accuracy: float
    f1: float
    sensitivity: float
    specificity: float
    raw_brier: float
    calibrated_brier: float
    raw_ece: float
    calibrated_ece: float
    max_roc_auc_gap: float | None = None
    max_sensitivity_gap: float = 0.0


def build_tabular_model(family: ModelFamily, *, seed: int = 42) -> Any:
    """Instantiate one of the four standardized Phase 3 tabular baseline estimators."""
    if family == "logistic_regression":
        return Pipeline(
            [
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=1000, random_state=seed)),
            ]
        )
    if family == "xgboost":
        return XGBClassifier(
            n_estimators=120,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.9,
            colsample_bytree=0.9,
            eval_metric="logloss",
            random_state=seed,
            n_jobs=2,
        )
    if family == "lightgbm":
        return LGBMClassifier(
            n_estimators=120,
            num_leaves=15,
            learning_rate=0.05,
            random_state=seed,
            verbose=-1,
            n_jobs=2,
        )
    if family == "catboost":
        return CatBoostClassifier(
            iterations=120,
            depth=4,
            learning_rate=0.05,
            random_seed=seed,
            verbose=0,
            thread_count=2,
        )
    raise ValueError(f"Unsupported model family: {family}")


def train_and_evaluate_baseline(
    *,
    dataset_name: str,
    split_type: str,
    splits: SplitIndices,
    feature_cols: list[str],
    target_col: str,
    model_family: ModelFamily,
    imputation: ImputationStrategy = "median_indicator",
    calibration_method: Literal["platt", "isotonic"] = "isotonic",
    subgroup_cols: list[str] | None = None,
    seed: int = 42,
) -> tuple[BaselineRunResult, Any, ProbabilityCalibrator]:
    """Train tabular baseline on train split, calibrate on cal split, evaluate on test split."""
    set_global_seed(seed)

    imputer = build_numeric_imputer(imputation, seed=seed)
    x_train = imputer.fit_transform(splits.train_df[feature_cols].to_numpy(dtype=float))
    x_cal = imputer.transform(splits.cal_df[feature_cols].to_numpy(dtype=float))
    x_test = imputer.transform(splits.test_df[feature_cols].to_numpy(dtype=float))

    y_train = splits.train_df[target_col].to_numpy(dtype=int)
    y_cal = splits.cal_df[target_col].to_numpy(dtype=int)
    y_test = splits.test_df[target_col].to_numpy(dtype=int)

    model = build_tabular_model(model_family, seed=seed)
    model.fit(x_train, y_train)

    cal_raw_probs = np.asarray(model.predict_proba(x_cal)[:, 1], dtype=float)
    test_raw_probs = np.asarray(model.predict_proba(x_test)[:, 1], dtype=float)

    calibrator = ProbabilityCalibrator(method=calibration_method).fit(cal_raw_probs, y_cal)
    test_cal_probs = calibrator.predict_proba(test_raw_probs)

    raw_cal_metrics = compute_calibration_metrics(y_test, test_raw_probs, n_bins=10)
    post_cal_metrics = compute_calibration_metrics(y_test, test_cal_probs, n_bins=10)

    preds = (test_cal_probs >= 0.5).astype(int)
    roc_auc = float(roc_auc_score(y_test, test_cal_probs)) if len(np.unique(y_test)) == 2 else 0.0
    pr_auc = (
        float(average_precision_score(y_test, test_cal_probs))
        if len(np.unique(y_test)) == 2
        else 0.0
    )

    max_auc_gap: float | None = None
    max_sens_gap = 0.0
    if subgroup_cols:
        sub_report = evaluate_subgroups(
            splits.test_df,
            y_test,
            test_cal_probs,
            group_cols=subgroup_cols,
        )
        max_auc_gap = sub_report.max_roc_auc_gap
        max_sens_gap = sub_report.max_sensitivity_gap

    result = BaselineRunResult(
        dataset_name=dataset_name,
        split_type=split_type,
        model_family=model_family,
        imputation=imputation,
        calibration_method=calibration_method,
        train_rows=len(splits.train_df),
        cal_rows=len(splits.cal_df),
        test_rows=len(splits.test_df),
        roc_auc=round(roc_auc, 4),
        pr_auc=round(pr_auc, 4),
        accuracy=round(float(accuracy_score(y_test, preds)), 4),
        f1=round(float(f1_score(y_test, preds, zero_division=0)), 4),
        sensitivity=round(float(recall_score(y_test, preds, pos_label=1, zero_division=0)), 4),
        specificity=round(float(recall_score(y_test, preds, pos_label=0, zero_division=0)), 4),
        raw_brier=round(raw_cal_metrics.brier_score, 4),
        calibrated_brier=round(post_cal_metrics.brier_score, 4),
        raw_ece=round(raw_cal_metrics.ece, 4),
        calibrated_ece=round(post_cal_metrics.ece, 4),
        max_roc_auc_gap=max_auc_gap,
        max_sensitivity_gap=max_sens_gap,
    )
    fitted_pipeline = Pipeline([("imputer", imputer), ("model", model)])
    return result, fitted_pipeline, calibrator
