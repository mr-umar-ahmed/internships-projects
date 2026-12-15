"""Domain clinical feature engineering with explicit `# TODO(umar):` core hooks."""

from __future__ import annotations

import os

import numpy as np
import pandas as pd


def engineer_clinical_features(df: pd.DataFrame, *, task: str) -> pd.DataFrame:
    """Add non-leaking row-wise clinical features for a given VitalSense task.

    Args:
        df: Input DataFrame containing validated raw features (no target column mutation).
        task: One of ``"pima_diabetes"``, ``"heart_disease"``, ``"uci_ckd"``, ``"synthea"``.

    Returns:
        Copy of ``df`` augmented with engineered numeric features.
    """
    out = df.copy()

    # Replace PIMA biological zeros with NaN prior to imputation (never treat 0 glucose as real).
    if task == "pima_diabetes":
        for col in ("Glucose", "BloodPressure", "SkinThickness", "Insulin", "BMI"):
            if col in out.columns:
                out[col] = out[col].replace(0, np.nan)

    # TODO(umar): Implement domain-specific clinical ratios & interaction features here!
    # Suggested high-value clinical features (row-wise only, zero cross-patient leakage):
    #   1. If task == "pima_diabetes":
    #        - `glucose_bmi_index = (Glucose * BMI) / 100.0` (metabolic load proxy)
    #        - `insulin_glucose_ratio = Insulin / (Glucose + 1.0)` (HOMA-IR style proxy)
    #   2. If task == "heart_disease":
    #        - `hr_reserve_ratio = max_heart_rate / np.maximum(220.0 - age, 30.0)`
    #        - `bp_age_product = resting_bp * age / 1000.0`
    #   3. If task == "synthea" (or longitudinal vitals):
    #        - `pulse_pressure = systolic_bp_mmhg - diastolic_bp_mmhg`
    #        - `mean_arterial_pressure = diastolic_bp_mmhg + pulse_pressure / 3.0`
    # Keep `USE_REFERENCE_FEATURES=1` unset when testing your own features!
    if os.getenv("USE_REFERENCE_FEATURES", "1") == "1":
        if task == "pima_diabetes" and {"Glucose", "BMI"}.issubset(out.columns):
            out["glucose_bmi_index"] = (out["Glucose"] * out["BMI"]) / 100.0
        elif task == "heart_disease" and {"max_heart_rate", "age"}.issubset(out.columns):
            out["hr_reserve_ratio"] = out["max_heart_rate"] / np.maximum(220.0 - out["age"], 30.0)
        elif task == "synthea" and {"systolic_bp_mmhg", "diastolic_bp_mmhg"}.issubset(out.columns):
            pulse_pressure = out["systolic_bp_mmhg"] - out["diastolic_bp_mmhg"]
            out["pulse_pressure"] = pulse_pressure
            out["mean_arterial_pressure"] = out["diastolic_bp_mmhg"] + pulse_pressure / 3.0

    return out
