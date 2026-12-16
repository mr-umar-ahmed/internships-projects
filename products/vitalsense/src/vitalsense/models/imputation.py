"""Missing-data imputation pipelines and leakage-free benchmarks (MICE vs median)."""

from __future__ import annotations

from typing import Any, Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel
from sklearn.impute import IterativeImputer, SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, f1_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ImputationStrategy = Literal["median", "median_indicator", "mice"]


class ImputationBenchmarkResult(BaseModel):
    """Comparison row for one imputation strategy on a fixed train/test split."""

    strategy: ImputationStrategy
    missing_rate: float
    roc_auc: float
    f1: float
    brier_score: float


def build_numeric_imputer(
    strategy: ImputationStrategy = "median_indicator",
    *,
    seed: int = 42,
) -> Any:
    """Create a scikit-learn numeric imputer (must be fitted on train split only)."""
    if strategy == "median":
        return SimpleImputer(strategy="median")
    if strategy == "median_indicator":
        return SimpleImputer(strategy="median", add_indicator=True)
    if strategy == "mice":
        return IterativeImputer(max_iter=10, random_state=seed, sample_posterior=False)
    raise ValueError(f"Unsupported imputation strategy: {strategy}")


def benchmark_imputation_strategies(
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    *,
    feature_cols: list[str],
    target_col: str,
    seed: int = 42,
) -> list[ImputationBenchmarkResult]:
    """Compare median, median+mask indicator, and MICE on identical train/test splits."""
    x_train_raw = train_df[feature_cols].to_numpy(dtype=float)
    x_test_raw = test_df[feature_cols].to_numpy(dtype=float)
    y_train = train_df[target_col].to_numpy(dtype=int)
    y_test = test_df[target_col].to_numpy(dtype=int)

    missing_rate = float(np.isnan(np.vstack([x_train_raw, x_test_raw])).mean())
    results: list[ImputationBenchmarkResult] = []

    for strategy in ("median", "median_indicator", "mice"):
        imputer = build_numeric_imputer(strategy, seed=seed)  # type: ignore[arg-type]
        pipe = Pipeline(
            [
                ("imputer", imputer),
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(max_iter=1000, random_state=seed)),
            ]
        )
        pipe.fit(x_train_raw, y_train)
        probs = np.asarray(pipe.predict_proba(x_test_raw)[:, 1], dtype=float)
        preds = (probs >= 0.5).astype(int)
        results.append(
            ImputationBenchmarkResult(
                strategy=strategy,  # type: ignore[arg-type]
                missing_rate=round(missing_rate, 4),
                roc_auc=round(float(roc_auc_score(y_test, probs)), 4),
                f1=round(float(f1_score(y_test, preds, zero_division=0)), 4),
                brier_score=round(float(brier_score_loss(y_test, probs)), 4),
            )
        )
    return results
