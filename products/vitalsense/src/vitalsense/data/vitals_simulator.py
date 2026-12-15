"""Longitudinal vitals time-series simulator with noise, missingness, and sensor drift."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field

from platform_core.data_contracts import VITALS_TIMESERIES_SCHEMA, validate_dataframe

VITAL_CHANNELS: list[str] = [
    "systolic_bp_mmhg",
    "diastolic_bp_mmhg",
    "heart_rate_bpm",
    "spo2_pct",
    "glucose_mg_dl",
    "sleep_hours",
    "steps_count",
]

CHANNEL_SCALES: dict[str, tuple[float, float]] = {
    "systolic_bp_mmhg": (125.0, 20.0),
    "diastolic_bp_mmhg": (80.0, 12.0),
    "heart_rate_bpm": (75.0, 12.0),
    "spo2_pct": (97.0, 2.0),
    "glucose_mg_dl": (115.0, 40.0),
    "sleep_hours": (6.8, 1.3),
    "steps_count": (5500.0, 2500.0),
}


class VitalsSimulatorConfig(BaseModel):
    """Configuration for synthetic multi-modal patient cohorts and vitals time series."""

    n_patients: int = Field(default=240, ge=20)
    seq_len: int = Field(default=14, ge=4)
    mcar_missing_rate: float = Field(default=0.08, ge=0.0, le=0.6)
    mnar_sleep_drop_prob: float = Field(default=0.15, ge=0.0, le=0.6)
    sensor_drift_per_step: float = Field(default=0.18, ge=0.0, le=2.0)
    seed: int = Field(default=42, ge=0)


def simulate_longitudinal_cohort(
    config: VitalsSimulatorConfig,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Generate synthetic patient tabular records, survival outcomes, and noisy vitals series."""
    rng = np.random.default_rng(config.seed)
    regions = ["south_urban", "south_rural", "north_urban", "north_rural"]
    patient_rows: list[dict[str, Any]] = []
    vitals_rows: list[dict[str, Any]] = []

    for idx in range(config.n_patients):
        pid = f"VS-TS-{idx + 1:05d}"
        age = float(np.clip(rng.normal(48.0, 14.0), 20.0, 85.0))
        sex_num = int(rng.choice([0, 1]))
        bmi = float(np.clip(rng.normal(26.5, 4.5), 16.0, 46.0))
        region = str(rng.choice(regions))

        # Latent metabolic & vascular risk factors drive multi-task labels and vitals trajectories
        metabolic_load = 0.035 * (age - 45.0) + 0.14 * (bmi - 25.0) + float(rng.normal(0.0, 0.7))
        vascular_load = 0.045 * (age - 45.0) + 0.25 * sex_num + float(rng.normal(0.0, 0.7))

        p_dm = 1.0 / (1.0 + np.exp(-(metabolic_load - 0.6)))
        p_htn = 1.0 / (1.0 + np.exp(-(vascular_load + 0.3 * metabolic_load - 0.3)))
        p_cvd = 1.0 / (1.0 + np.exp(-(0.8 * vascular_load + 0.4 * metabolic_load - 1.1)))
        p_ckd = 1.0 / (1.0 + np.exp(-(0.6 * vascular_load + 0.6 * metabolic_load - 1.3)))

        has_dm = int(rng.random() < p_dm)
        has_htn = int(rng.random() < p_htn)
        has_cvd = int(rng.random() < p_cvd)
        has_ckd = int(rng.random() < p_ckd)

        # Survival time-to-event (higher combined hazard -> shorter event time)
        hazard = np.exp(0.55 * has_htn + 0.7 * has_dm + 0.9 * has_cvd + 0.02 * (age - 45.0))
        raw_time = float(rng.exponential(scale=720.0 / max(hazard, 0.2)))
        censor_time = float(rng.uniform(180.0, 900.0))
        event_observed = int(raw_time <= censor_time)
        duration_days = round(float(np.clip(min(raw_time, censor_time), 5.0, 900.0)), 1)

        patient_rows.append(
            {
                "patient_id": pid,
                "age": round(age, 1),
                "sex_num": sex_num,
                "bmi": round(bmi, 1),
                "region": region,
                "baseline_sbp": round(115.0 + 18.0 * has_htn + 0.2 * (age - 30.0), 1),
                "baseline_glucose": round(92.0 + 52.0 * has_dm + 1.2 * (bmi - 24.0), 1),
                "diabetes": has_dm,
                "hypertension": has_htn,
                "cvd": has_cvd,
                "ckd": has_ckd,
                "duration_days": duration_days,
                "event_observed": event_observed,
            }
        )

        sbp_base = 116.0 + 22.0 * has_htn + 8.0 * has_ckd + 0.2 * max(0.0, age - 35.0)
        glu_base = 92.0 + 58.0 * has_dm + 1.5 * max(0.0, bmi - 25.0)
        hr_base = 72.0 + 7.0 * has_cvd
        spo2_base = 98.2 - 1.8 * has_cvd
        drift_sign = float(rng.choice([-1.0, 1.0]))

        for step in range(config.seq_len):
            diurnal = float(np.sin(2.0 * np.pi * step / 7.0))
            drift = drift_sign * config.sensor_drift_per_step * step
            sbp = float(np.clip(sbp_base + 2.5 * diurnal + drift + rng.normal(0, 6.0), 80, 230))
            dbp = float(np.clip(sbp - rng.uniform(32.0, 48.0), 45, 140))
            hr = float(np.clip(hr_base + 3.0 * diurnal + rng.normal(0, 6.0), 42, 165))
            spo2 = float(np.clip(spo2_base - 0.05 * drift + rng.normal(0, 0.7), 82, 100))
            glucose = float(
                np.clip(glu_base + 5.0 * diurnal + drift + rng.normal(0, 12.0), 50, 420)
            )
            sleep = float(np.clip(rng.normal(6.9 - 0.5 * has_cvd, 1.0), 2.5, 11.5))
            steps = float(int(np.clip(rng.normal(6200 - 1500 * has_cvd, 1700), 200, 22000)))

            row: dict[str, Any] = {
                "patient_id": pid,
                "step_idx": step,
                "systolic_bp_mmhg": round(sbp, 1),
                "diastolic_bp_mmhg": round(dbp, 1),
                "heart_rate_bpm": round(hr, 1),
                "spo2_pct": round(spo2, 1),
                "glucose_mg_dl": round(glucose, 1),
                "sleep_hours": round(sleep, 1),
                "steps_count": steps,
            }

            # MNAR: poor sleep correlates with missing wearable sleep/steps sync
            if sleep < 5.5 and rng.random() < config.mnar_sleep_drop_prob:
                row["sleep_hours"] = np.nan
                row["steps_count"] = np.nan

            # MCAR sensor dropout across channels
            for ch in VITAL_CHANNELS:
                if rng.random() < config.mcar_missing_rate:
                    row[ch] = np.nan

            # Keep BP ordering valid when both BP readings are observed
            if (
                pd.notna(row["systolic_bp_mmhg"])
                and pd.notna(row["diastolic_bp_mmhg"])
                and float(row["systolic_bp_mmhg"]) <= float(row["diastolic_bp_mmhg"])
            ):
                row["diastolic_bp_mmhg"] = round(float(row["systolic_bp_mmhg"]) - 20.0, 1)

            vitals_rows.append(row)

    tabular_df = pd.DataFrame(patient_rows)
    vitals_df = pd.DataFrame(vitals_rows)
    validate_dataframe(vitals_df, VITALS_TIMESERIES_SCHEMA, "simulated_vitals", raise_on_error=True)
    return tabular_df, vitals_df


def build_masked_sequence_tensor(
    vitals_df: pd.DataFrame,
    patient_ids: list[str],
    *,
    seq_len: int,
) -> np.ndarray:
    """Convert longitudinal vitals DataFrame into `(N, seq_len, 2 * C)` values + missingness mask."""
    n_channels = len(VITAL_CHANNELS)
    out = np.zeros((len(patient_ids), seq_len, 2 * n_channels), dtype=np.float32)
    grouped = {
        str(pid): grp.sort_values("step_idx") for pid, grp in vitals_df.groupby("patient_id")
    }

    for i, pid in enumerate(patient_ids):
        grp = grouped.get(pid)
        if grp is None:
            continue
        for _, row in grp.iterrows():
            step = int(row["step_idx"])
            if not (0 <= step < seq_len):
                continue
            for c_idx, ch in enumerate(VITAL_CHANNELS):
                val = row[ch]
                if pd.notna(val):
                    mean, std = CHANNEL_SCALES[ch]
                    out[i, step, c_idx] = float((float(val) - mean) / std)
                    out[i, step, n_channels + c_idx] = 1.0
    return out
