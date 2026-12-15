"""Dataset auditing and normalization for bundled public VitalSense datasets."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from platform_core.data_contracts import (
    CKD_SCHEMA,
    HEART_DISEASE_SCHEMA,
    PIMA_DIABETES_SCHEMA,
    STROKE_SCHEMA,
    ValidationReport,
    validate_dataframe,
)


def find_repo_root(start: Path | None = None) -> Path:
    """Walk upward from `start` until `pyproject.toml` workspace root is located."""
    current = (start or Path(__file__)).resolve()
    for parent in [current, *current.parents]:
        if (parent / "pyproject.toml").exists() and (parent / "platform-core").exists():
            return parent
    raise FileNotFoundError("Could not locate monorepo root containing pyproject.toml")


def normalize_heart_disease(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize legacy Statlog `heart_disease.csv` columns and binary target."""
    cleaned = df.copy()
    cleaned.columns = [str(c).strip() for c in cleaned.columns]
    rename_map = {
        "chest pain type": "chest_pain_type",
        "resting blood pressure": "resting_bp",
        "serum cholestoral": "serum_cholesterol",
        "fasting blood sugar": "fasting_blood_sugar",
        "resting electrocardiographic results": "resting_ecg",
        "max heart rate": "max_heart_rate",
        "exercise induced angina": "exercise_induced_angina",
        "ST segment": "st_slope",
        "major vessels": "major_vessels",
        "heart disease": "target",
    }
    cleaned = cleaned.rename(columns=rename_map)
    # Statlog encodes presence as 2 and absence as 1; normalize to {0, 1}.
    if cleaned["target"].isin([1, 2]).all():
        cleaned["target"] = (cleaned["target"] == 2).astype(int)
    return cleaned


def normalize_ckd(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize UCI `kidney_disease.csv` messy strings and binary target."""
    cleaned = df.copy()
    cleaned.columns = [str(c).strip() for c in cleaned.columns]
    for col in cleaned.select_dtypes(include=["object", "string"]).columns:
        cleaned[col] = (
            cleaned[col].astype("string").str.strip().replace({"": pd.NA, "?": pd.NA, "\t?": pd.NA})
        )
    for binary_col in ("htn", "dm"):
        if binary_col in cleaned.columns:
            cleaned[binary_col] = cleaned[binary_col].map({"yes": 1, "no": 0}).astype("Int64")
    for numeric_col in ("age", "bp", "bgr", "bu", "sc", "hemo"):
        if numeric_col in cleaned.columns:
            cleaned[numeric_col] = pd.to_numeric(cleaned[numeric_col], errors="coerce")
    cleaned["target"] = cleaned["classification"].astype("string").str.strip().eq("ckd").astype(int)
    return cleaned[["age", "bp", "bgr", "bu", "sc", "hemo", "htn", "dm", "target"]]


def normalize_stroke(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize Kaggle `stroke.csv` numeric types."""
    cleaned = df.copy()
    cleaned["bmi"] = pd.to_numeric(cleaned["bmi"], errors="coerce")
    return cleaned


def audit_legacy_datasets(
    datasets_dir: Path | None = None,
    output_dir: Path | None = None,
) -> list[ValidationReport]:
    """Validate bundled legacy CSVs against Pandera contracts and optionally save normalized CSVs."""
    root = find_repo_root()
    src_dir = datasets_dir or (root / "legacy" / "SmartHealthcareAssistant" / "datasets")
    reports: list[ValidationReport] = []

    pima_df = pd.read_csv(src_dir / "diabetes.csv")
    reports.append(validate_dataframe(pima_df, PIMA_DIABETES_SCHEMA, "pima_diabetes"))

    heart_df = normalize_heart_disease(pd.read_csv(src_dir / "heart_disease.csv"))
    reports.append(validate_dataframe(heart_df, HEART_DISEASE_SCHEMA, "statlog_heart_disease"))

    ckd_df = normalize_ckd(pd.read_csv(src_dir / "kidney_disease.csv"))
    reports.append(validate_dataframe(ckd_df, CKD_SCHEMA, "uci_ckd"))

    stroke_df = normalize_stroke(pd.read_csv(src_dir / "stroke.csv"))
    reports.append(validate_dataframe(stroke_df, STROKE_SCHEMA, "healthcare_stroke"))

    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        pima_df.to_csv(output_dir / "pima_diabetes.csv", index=False)
        heart_df.to_csv(output_dir / "statlog_heart_disease.csv", index=False)
        ckd_df.to_csv(output_dir / "uci_ckd.csv", index=False)
        stroke_df.to_csv(output_dir / "healthcare_stroke.csv", index=False)

    return reports


def main() -> int:
    """CLI entrypoint for auditing VitalSense bundled datasets."""
    parser = argparse.ArgumentParser(description="Audit VitalSense datasets against contracts.")
    parser.add_argument(
        "--export-dir",
        type=Path,
        default=None,
        help="Optional directory to write normalized CSV outputs.",
    )
    args = parser.parse_args()
    reports = audit_legacy_datasets(output_dir=args.export_dir)
    all_valid = True
    for report in reports:
        status = "PASS" if report.valid else "FAIL"
        print(
            f"[{status}] {report.dataset_name}: rows={report.row_count} errors={report.error_count}"
        )
        if not report.valid:
            all_valid = False
            for err in report.errors:
                print(f"  - {err}")
    return 0 if all_valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
