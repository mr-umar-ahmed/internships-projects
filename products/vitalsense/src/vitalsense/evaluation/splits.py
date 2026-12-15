"""Leakage-free splitting strategies: patient-level, temporal, and external cohort."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
from sklearn.model_selection import GroupShuffleSplit, StratifiedShuffleSplit


@dataclass(frozen=True)
class SplitIndices:
    """Train/calibration/test DataFrames with verified isolation invariants."""

    train_df: pd.DataFrame
    cal_df: pd.DataFrame
    test_df: pd.DataFrame


def patient_level_split(
    df: pd.DataFrame,
    *,
    patient_col: str = "patient_id",
    target_col: str = "target",
    test_size: float = 0.2,
    cal_size: float = 0.15,
    seed: int = 42,
) -> SplitIndices:
    """Split DataFrame ensuring no patient appears across train, calibration, or test."""
    if patient_col not in df.columns:
        # Row-level fallback when dataset has no longitudinal patient_id column.
        splitter = StratifiedShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
        train_cal_idx, test_idx = next(splitter.split(df, df[target_col]))
        train_cal_df = df.iloc[train_cal_idx].reset_index(drop=True)
        test_df = df.iloc[test_idx].reset_index(drop=True)

        cal_rel = cal_size / (1.0 - test_size)
        cal_splitter = StratifiedShuffleSplit(n_splits=1, test_size=cal_rel, random_state=seed + 1)
        tr_idx, cal_idx = next(cal_splitter.split(train_cal_df, train_cal_df[target_col]))
        return SplitIndices(
            train_df=train_cal_df.iloc[tr_idx].reset_index(drop=True),
            cal_df=train_cal_df.iloc[cal_idx].reset_index(drop=True),
            test_df=test_df,
        )

    groups = df[patient_col]
    gss_test = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
    train_cal_idx, test_idx = next(gss_test.split(df, df[target_col], groups=groups))
    train_cal_df = df.iloc[train_cal_idx].reset_index(drop=True)
    test_df = df.iloc[test_idx].reset_index(drop=True)

    cal_rel = cal_size / (1.0 - test_size)
    gss_cal = GroupShuffleSplit(n_splits=1, test_size=cal_rel, random_state=seed + 1)
    tr_idx, cal_idx = next(
        gss_cal.split(train_cal_df, train_cal_df[target_col], groups=train_cal_df[patient_col])
    )
    train_df = train_cal_df.iloc[tr_idx].reset_index(drop=True)
    cal_df = train_cal_df.iloc[cal_idx].reset_index(drop=True)

    train_ids = set(train_df[patient_col])
    cal_ids = set(cal_df[patient_col])
    test_ids = set(test_df[patient_col])
    if not (
        train_ids.isdisjoint(cal_ids)
        and train_ids.isdisjoint(test_ids)
        and cal_ids.isdisjoint(test_ids)
    ):
        raise AssertionError("Patient leakage detected across train/cal/test splits")
    return SplitIndices(train_df=train_df, cal_df=cal_df, test_df=test_df)


def temporal_split(
    df: pd.DataFrame,
    *,
    time_col: str,
    train_frac: float = 0.65,
    cal_frac: float = 0.15,
) -> SplitIndices:
    """Chronological split sorting by `time_col` so future rows never enter training."""
    if time_col not in df.columns:
        raise ValueError(f"time_col '{time_col}' missing from DataFrame")
    ordered = df.sort_values(time_col, kind="mergesort").reset_index(drop=True)
    n = len(ordered)
    n_train = max(1, int(n * train_frac))
    n_cal = max(1, int(n * cal_frac))
    train_df = ordered.iloc[:n_train].reset_index(drop=True)
    cal_df = ordered.iloc[n_train : n_train + n_cal].reset_index(drop=True)
    test_df = ordered.iloc[n_train + n_cal :].reset_index(drop=True)
    if test_df.empty:
        raise ValueError("Dataset too small for non-empty temporal test split")
    return SplitIndices(train_df=train_df, cal_df=cal_df, test_df=test_df)


def external_cohort_split(
    source_df: pd.DataFrame,
    external_df: pd.DataFrame,
    *,
    target_col: str = "target",
    cal_frac: float = 0.2,
    seed: int = 42,
) -> SplitIndices:
    """Train/calibrate on `source_df` and evaluate generalization strictly on `external_df`."""
    splitter = StratifiedShuffleSplit(n_splits=1, test_size=cal_frac, random_state=seed)
    tr_idx, cal_idx = next(splitter.split(source_df, source_df[target_col]))
    return SplitIndices(
        train_df=source_df.iloc[tr_idx].reset_index(drop=True),
        cal_df=source_df.iloc[cal_idx].reset_index(drop=True),
        test_df=external_df.reset_index(drop=True),
    )
