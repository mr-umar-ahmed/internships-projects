"""Dataset downloaders, Synthea Indian-style cohort generator, and MIMIC stub loader."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pandas as pd

from platform_core.data_contracts import (
    HEART_DISEASE_SCHEMA,
    VITALS_TIMESERIES_SCHEMA,
    validate_dataframe,
)
from vitalsense.data.audit import find_repo_root

UCI_CLEVELAND_URL = "https://archive.ics.uci.edu/ml/machine-learning-databases/heart-disease/processed.cleveland.data"
CLEVELAND_COLUMNS = [
    "age",
    "sex",
    "chest_pain_type",
    "resting_bp",
    "serum_cholesterol",
    "fasting_blood_sugar",
    "resting_ecg",
    "max_heart_rate",
    "exercise_induced_angina",
    "oldpeak",
    "st_slope",
    "major_vessels",
    "thal",
    "target",
]


class MimicCredentialError(RuntimeError):
    """Raised when MIMIC-IV/III is requested without local PhysioNet-credentialed files."""


def load_mimic_stub(mimic_dir: Path | None = None) -> pd.DataFrame:
    """Stub loader for PhysioNet MIMIC data (never bundled or auto-downloaded)."""
    if mimic_dir is None or not mimic_dir.exists():
        raise MimicCredentialError(
            "MIMIC data requires an approved PhysioNet DUA and local download. "
            "Pass --mimic-dir pointing to your local credentialed extract."
        )
    admissions_file = mimic_dir / "admissions.csv"
    if not admissions_file.exists():
        raise MimicCredentialError(f"Expected admissions.csv in {mimic_dir}")
    return pd.read_csv(admissions_file)


def download_uci_cleveland(dest_path: Path, timeout_s: float = 15.0) -> Path:
    """Download and normalize UCI Cleveland Heart Disease dataset into `dest_path`."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    response = httpx.get(UCI_CLEVELAND_URL, timeout=timeout_s, follow_redirects=True)
    response.raise_for_status()

    rows = [line.split(",") for line in response.text.strip().splitlines() if line.strip()]
    df = pd.DataFrame(rows, columns=CLEVELAND_COLUMNS).replace("?", pd.NA)
    for col in CLEVELAND_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["sex"] = df["sex"].astype(int)
    df["chest_pain_type"] = df["chest_pain_type"].astype(int)
    df["fasting_blood_sugar"] = df["fasting_blood_sugar"].astype(int)
    df["resting_ecg"] = df["resting_ecg"].astype(int)
    df["exercise_induced_angina"] = df["exercise_induced_angina"].astype(int)
    df["st_slope"] = df["st_slope"].astype(int)
    df["target"] = (df["target"] > 0).astype(int)
    validate_dataframe(df, HEART_DISEASE_SCHEMA, "uci_cleveland", raise_on_error=True)
    df.to_csv(dest_path, index=False)
    return dest_path


def generate_synthea_indian_cohort(
    config_path: Path,
    output_dir: Path,
    *,
    num_patients: int | None = None,
    seed: int | None = None,
) -> tuple[Path, Path]:
    """Generate a deterministic synthetic Indian-style cohort and longitudinal vitals."""
    config: dict[str, Any] = json.loads(config_path.read_text(encoding="utf-8"))
    n_patients = num_patients or int(config["num_patients"])
    rng = np.random.default_rng(seed if seed is not None else int(config["seed"]))

    regions = list(config["regions"].keys())
    region_probs = list(config["regions"].values())
    sexes = list(config["sex_weights"].keys())
    sex_probs = list(config["sex_weights"].values())

    ages = np.clip(
        rng.normal(
            loc=float(config["age_distribution"]["mean"]),
            scale=float(config["age_distribution"]["std"]),
            size=n_patients,
        ),
        float(config["age_distribution"]["min"]),
        float(config["age_distribution"]["max"]),
    ).round(1)

    cohort_rows: list[dict[str, Any]] = []
    vitals_rows: list[dict[str, Any]] = []
    priors = config["baseline_prevalence_priors"]

    for idx in range(n_patients):
        patient_id = f"SYN-IN-{idx + 1:05d}"
        age = float(ages[idx])
        sex = str(rng.choice(sexes, p=sex_probs))
        region = str(rng.choice(regions, p=region_probs))
        age_factor = max(0.3, (age - 20.0) / 40.0)

        has_htn = int(rng.random() < min(0.85, float(priors["hypertension"]) * age_factor))
        has_dm = int(rng.random() < min(0.80, float(priors["diabetes"]) * age_factor))
        has_cvd = int(rng.random() < min(0.75, float(priors["cvd"]) * (age_factor + 0.5 * has_htn)))
        has_ckd = int(rng.random() < min(0.70, float(priors["ckd"]) * (age_factor + 0.4 * has_dm)))

        cohort_rows.append(
            {
                "patient_id": patient_id,
                "age": age,
                "sex": sex,
                "region": region,
                "hospital_site_id": f"SITE-{(idx % 4) + 1}",
                "diabetes": has_dm,
                "hypertension": has_htn,
                "cvd": has_cvd,
                "ckd": has_ckd,
            }
        )

        base_sbp = 115.0 + 22.0 * has_htn + 0.25 * max(0.0, age - 30.0)
        base_glucose = 95.0 + 55.0 * has_dm
        for step in range(6):
            sbp = float(np.clip(base_sbp + rng.normal(0.0, 7.0) + 0.8 * step * has_htn, 85, 220))
            dbp = float(np.clip(sbp - rng.uniform(32.0, 50.0), 50, 130))
            vitals_rows.append(
                {
                    "patient_id": patient_id,
                    "step_idx": step,
                    "systolic_bp_mmhg": round(sbp, 1),
                    "diastolic_bp_mmhg": round(dbp, 1),
                    "heart_rate_bpm": round(float(np.clip(74.0 + rng.normal(0, 8), 45, 140)), 1),
                    "spo2_pct": round(
                        float(np.clip(98.0 - 1.5 * has_cvd + rng.normal(0, 0.8), 85, 100)), 1
                    ),
                    "glucose_mg_dl": round(
                        float(np.clip(base_glucose + rng.normal(0, 14), 55, 380)), 1
                    ),
                    "sleep_hours": round(float(np.clip(rng.normal(6.8, 1.1), 3.0, 11.0)), 1),
                    "steps_count": int(
                        np.clip(rng.normal(5800 - 1200 * has_cvd, 1800), 300, 20000)
                    ),
                }
            )

    output_dir.mkdir(parents=True, exist_ok=True)
    cohort_path = output_dir / "synthea_indian_cohort.csv"
    vitals_path = output_dir / "synthea_indian_vitals.csv"
    pd.DataFrame(cohort_rows).to_csv(cohort_path, index=False)
    vitals_df = pd.DataFrame(vitals_rows)
    validate_dataframe(
        vitals_df, VITALS_TIMESERIES_SCHEMA, "synthea_indian_vitals", raise_on_error=True
    )
    vitals_df.to_csv(vitals_path, index=False)
    return cohort_path, vitals_path


def main() -> int:
    """CLI entrypoint for VitalSense dataset retrieval & synthetic cohort generation."""
    parser = argparse.ArgumentParser(
        description="VitalSense dataset downloader & cohort generator."
    )
    parser.add_argument(
        "--dataset",
        choices=["synthea", "cleveland", "mimic"],
        default="synthea",
    )
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--num-patients", type=int, default=200)
    args = parser.parse_args()

    root = find_repo_root()
    out_dir = args.output_dir or (root / "data" / "raw" / "vitalsense")
    if args.dataset == "synthea":
        cfg = root / "products" / "vitalsense" / "configs" / "synthea_indian_cohort.json"
        cohort_path, vitals_path = generate_synthea_indian_cohort(
            cfg, out_dir, num_patients=args.num_patients
        )
        print(f"Generated synthetic cohort: {cohort_path} and {vitals_path}")
        return 0
    if args.dataset == "cleveland":
        path = download_uci_cleveland(out_dir / "uci_cleveland.csv")
        print(f"Downloaded UCI Cleveland: {path}")
        return 0
    load_mimic_stub(None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
