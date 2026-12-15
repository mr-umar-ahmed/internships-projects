"""Reproducible CLI runner for Phase 3 VitalSense tabular baselines & calibration benchmarks."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Literal

import pandas as pd

from platform_core.registry import MLflowRegistryClient
from platform_core.training import load_hydra_config
from vitalsense.data.audit import find_repo_root, normalize_heart_disease
from vitalsense.data.download import generate_synthea_indian_cohort
from vitalsense.evaluation import add_age_bands, patient_level_split
from vitalsense.features import engineer_clinical_features
from vitalsense.models.imputation import benchmark_imputation_strategies
from vitalsense.models.tabular import (
    BaselineRunResult,
    ModelFamily,
    train_and_evaluate_baseline,
)


def _prepare_synthea_cvd_dataset(
    root: Path, work_dir: Path, *, num_patients: int = 300
) -> pd.DataFrame:
    cfg = root / "products" / "vitalsense" / "configs" / "synthea_indian_cohort.json"
    cohort_path, vitals_path = generate_synthea_indian_cohort(
        cfg, work_dir / "synthea_tmp", num_patients=num_patients
    )
    cohort_df = pd.read_csv(cohort_path)
    vitals_df = pd.read_csv(vitals_path)
    # Keep latest pre-assessment snapshot per patient for tabular risk baseline
    latest_vitals = vitals_df.sort_values("step_idx").groupby("patient_id").last().reset_index()
    merged = cohort_df.merge(latest_vitals, on="patient_id", how="inner")
    merged = engineer_clinical_features(merged, task="synthea")
    merged["sex_num"] = (
        merged["sex"].map({"female": 0, "male": 1, "other": 2}).fillna(2).astype(int)
    )
    return add_age_bands(merged, age_col="age")


def run_baselines_benchmark(
    *,
    output_dir: Path | None = None,
    mlflow_db_path: Path | None = None,
    overrides: list[str] | None = None,
) -> dict[str, Any]:
    """Run all Phase 3 VitalSense baselines, imputation benchmarks, and subgroup audits."""
    root = find_repo_root()
    cfg_dir = root / "products" / "vitalsense" / "configs"
    cfg = load_hydra_config(cfg_dir, config_name="baselines", overrides=overrides or [])
    extra = cfg.model_extra or {}
    families: list[ModelFamily] = list(
        extra.get("model_families", ["logistic_regression", "xgboost", "lightgbm", "catboost"])
    )
    imputation = str(extra.get("imputation", "median_indicator"))
    calibration_method: Literal["platt", "isotonic"] = str(
        extra.get("calibration_method", "isotonic")
    )  # type: ignore[assignment]

    out_dir = output_dir or (root / "data" / "artifacts" / "vitalsense")
    out_dir.mkdir(parents=True, exist_ok=True)
    legacy_data = root / "legacy" / "SmartHealthcareAssistant" / "datasets"

    # 1. PIMA Diabetes
    pima_df = engineer_clinical_features(
        pd.read_csv(legacy_data / "diabetes.csv"), task="pima_diabetes"
    )
    pima_df = add_age_bands(pima_df, age_col="Age")
    pima_features = [c for c in pima_df.columns if c not in {"Outcome", "age_band"}]
    pima_splits = patient_level_split(
        pima_df, patient_col="__none__", target_col="Outcome", seed=cfg.seed
    )

    # 2. Statlog Heart Disease
    heart_df = engineer_clinical_features(
        normalize_heart_disease(pd.read_csv(legacy_data / "heart_disease.csv")),
        task="heart_disease",
    )
    heart_df = add_age_bands(heart_df, age_col="age")
    heart_features = [c for c in heart_df.columns if c not in {"target", "age_band"}]
    heart_splits = patient_level_split(
        heart_df, patient_col="__none__", target_col="target", seed=cfg.seed
    )

    # 3. Synthea Indian-style Cohort (patient-level split + age/sex/region subgroups)
    synthea_df = _prepare_synthea_cvd_dataset(
        root, out_dir, num_patients=300 if cfg.mode == "smoke" else 800
    )
    synthea_features = [
        c
        for c in [
            "age",
            "sex_num",
            "systolic_bp_mmhg",
            "diastolic_bp_mmhg",
            "heart_rate_bpm",
            "spo2_pct",
            "glucose_mg_dl",
            "sleep_hours",
            "steps_count",
            "pulse_pressure",
            "mean_arterial_pressure",
        ]
        if c in synthea_df.columns
    ]
    synthea_splits = patient_level_split(
        synthea_df, patient_col="patient_id", target_col="hypertension", seed=cfg.seed
    )

    tasks = [
        ("pima_diabetes", "stratified", pima_splits, pima_features, "Outcome", ["age_band"]),
        (
            "statlog_heart",
            "stratified",
            heart_splits,
            heart_features,
            "target",
            ["age_band", "sex"],
        ),
        (
            "synthea_indian_htn",
            "patient_level",
            synthea_splits,
            synthea_features,
            "hypertension",
            ["age_band", "sex", "region"],
        ),
    ]

    db_file = mlflow_db_path or (out_dir / "mlflow_phase3.db")
    registry = MLflowRegistryClient(f"sqlite:///{db_file.resolve().as_posix()}")

    run_results: list[BaselineRunResult] = []
    for ds_name, split_type, splits, feat_cols, target_col, sub_cols in tasks:
        for family in families:
            res, fitted_pipeline, _ = train_and_evaluate_baseline(
                dataset_name=ds_name,
                split_type=split_type,
                splits=splits,
                feature_cols=feat_cols,
                target_col=target_col,
                model_family=family,
                imputation=imputation,  # type: ignore[arg-type]
                calibration_method=calibration_method,
                subgroup_cols=sub_cols,
                seed=cfg.seed,
            )
            run_results.append(res)
            registry.log_sklearn_run(
                experiment_name=cfg.experiment_name,
                run_name=f"{ds_name}_{family}",
                params={
                    "dataset": ds_name,
                    "model_family": family,
                    "imputation": imputation,
                    "calibration": calibration_method,
                    "seed": cfg.seed,
                },
                metrics={
                    "roc_auc": res.roc_auc,
                    "pr_auc": res.pr_auc,
                    "f1": res.f1,
                    "calibrated_brier": res.calibrated_brier,
                    "calibrated_ece": res.calibrated_ece,
                },
                model=fitted_pipeline,
            )

    imputation_bench = benchmark_imputation_strategies(
        pima_splits.train_df,
        pima_splits.test_df,
        feature_cols=pima_features,
        target_col="Outcome",
        seed=cfg.seed,
    )

    payload = {
        "runs": [r.model_dump() for r in run_results],
        "imputation_benchmark_pima": [b.model_dump() for b in imputation_bench],
    }
    json_path = out_dir / "baselines_benchmark.json"
    csv_path = out_dir / "baselines_benchmark.csv"
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    pd.DataFrame(payload["runs"]).to_csv(csv_path, index=False)
    return payload


def main() -> int:
    """CLI entrypoint for `python -m vitalsense.models.train_baselines`."""
    parser = argparse.ArgumentParser(description="Run VitalSense Phase 3 tabular baselines.")
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()
    payload = run_baselines_benchmark(output_dir=args.output_dir)
    df = pd.DataFrame(payload["runs"])
    print(
        df[
            [
                "dataset_name",
                "model_family",
                "roc_auc",
                "f1",
                "raw_ece",
                "calibrated_ece",
                "max_roc_auc_gap",
            ]
        ].to_string(index=False)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
