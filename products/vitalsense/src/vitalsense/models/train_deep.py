"""CPU-first CLI trainer for Phase 4 deep multi-task, survival, and conformal models."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import torch
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

from platform_core.registry import MLflowRegistryClient
from platform_core.training import load_hydra_config, set_global_seed
from vitalsense.data.audit import find_repo_root
from vitalsense.data.vitals_simulator import (
    VitalsSimulatorConfig,
    build_masked_sequence_tensor,
    simulate_longitudinal_cohort,
)
from vitalsense.evaluation import patient_level_split
from vitalsense.models.deep import (
    MULTITASK_TARGETS,
    MultiTaskRiskNet,
    compute_multitask_loss,
)
from vitalsense.models.survival import DeepSurvNet, LinearCoxBaseline, train_survival_model
from vitalsense.models.uncertainty import (
    DeepEnsemblePredictor,
    SplitConformalClassifier,
    mc_dropout_predict,
)


def _train_single_multitask_member(
    *,
    x_tab_tr: np.ndarray,
    x_seq_tr: np.ndarray,
    y_tr: np.ndarray,
    epochs: int,
    seed: int,
) -> MultiTaskRiskNet:
    set_global_seed(seed)
    model = MultiTaskRiskNet(
        num_tab_features=x_tab_tr.shape[1],
        num_seq_channels=x_seq_tr.shape[2],
        num_tasks=len(MULTITASK_TARGETS),
        d_model=32,
        dropout=0.2,
    )
    optimizer = torch.optim.AdamW(model.parameters(), lr=5e-3, weight_decay=1e-4)
    xt = torch.tensor(x_tab_tr, dtype=torch.float32)
    xs = torch.tensor(x_seq_tr, dtype=torch.float32)
    yt = torch.tensor(y_tr, dtype=torch.float32)

    model.train()
    for _ in range(epochs):
        optimizer.zero_grad()
        logits = model(xt, xs)
        loss = compute_multitask_loss(logits, yt, model.task_log_vars)
        loss.backward()
        optimizer.step()
    model.eval()
    return model


def run_deep_pipeline(
    *,
    output_dir: Path | None = None,
    overrides: list[str] | None = None,
) -> dict[str, Any]:
    """Train multi-task FT-Transformer+CNN-GRU ensemble, DeepSurv, and conformal deferral."""
    root = find_repo_root()
    cfg_dir = root / "products" / "vitalsense" / "configs"
    cfg = load_hydra_config(cfg_dir, config_name="deep", overrides=overrides or [])
    extra = cfg.model_extra or {}

    n_patients = int(extra.get("n_patients", 240 if cfg.mode == "smoke" else 800))
    seq_len = int(extra.get("seq_len", 14))
    epochs = int(extra.get("epochs", 12 if cfg.mode == "smoke" else 35))
    ensemble_size = int(extra.get("ensemble_size", 2))
    alpha = float(extra.get("conformal_alpha", 0.10))

    out_dir = output_dir or (root / "data" / "artifacts" / "vitalsense")
    out_dir.mkdir(parents=True, exist_ok=True)

    tab_df, vitals_df = simulate_longitudinal_cohort(
        VitalsSimulatorConfig(n_patients=n_patients, seq_len=seq_len, seed=cfg.seed)
    )
    splits = patient_level_split(tab_df, patient_col="patient_id", target_col="cvd", seed=cfg.seed)

    tab_cols = ["age", "sex_num", "bmi", "baseline_sbp", "baseline_glucose"]
    scaler = StandardScaler()
    x_tab_tr = scaler.fit_transform(splits.train_df[tab_cols].to_numpy(dtype=np.float32))
    x_tab_cal = scaler.transform(splits.cal_df[tab_cols].to_numpy(dtype=np.float32))
    x_tab_te = scaler.transform(splits.test_df[tab_cols].to_numpy(dtype=np.float32))

    x_seq_tr = build_masked_sequence_tensor(
        vitals_df, splits.train_df["patient_id"].astype(str).tolist(), seq_len=seq_len
    )
    x_seq_cal = build_masked_sequence_tensor(
        vitals_df, splits.cal_df["patient_id"].astype(str).tolist(), seq_len=seq_len
    )
    x_seq_te = build_masked_sequence_tensor(
        vitals_df, splits.test_df["patient_id"].astype(str).tolist(), seq_len=seq_len
    )

    y_tr = splits.train_df[list(MULTITASK_TARGETS)].to_numpy(dtype=np.float32)
    y_cal = splits.cal_df[list(MULTITASK_TARGETS)].to_numpy(dtype=int)
    y_te = splits.test_df[list(MULTITASK_TARGETS)].to_numpy(dtype=int)

    members = [
        _train_single_multitask_member(
            x_tab_tr=x_tab_tr,
            x_seq_tr=x_seq_tr,
            y_tr=y_tr,
            epochs=epochs,
            seed=cfg.seed + idx * 17,
        )
        for idx in range(ensemble_size)
    ]
    ensemble = DeepEnsemblePredictor(members)

    xt_cal = torch.tensor(x_tab_cal, dtype=torch.float32)
    xs_cal = torch.tensor(x_seq_cal, dtype=torch.float32)
    xt_te = torch.tensor(x_tab_te, dtype=torch.float32)
    xs_te = torch.tensor(x_seq_te, dtype=torch.float32)

    cal_probs, _ = ensemble.predict_proba_with_uncertainty(xt_cal, xs_cal)
    ens_probs, ens_stds = ensemble.predict_proba_with_uncertainty(xt_te, xs_te)
    mc_probs, mc_stds = mc_dropout_predict(members[0], xt_te, xs_te, n_samples=10)

    task_metrics: dict[str, dict[str, Any]] = {}
    for t_idx, task_name in enumerate(MULTITASK_TARGETS):
        auc = (
            float(roc_auc_score(y_te[:, t_idx], ens_probs[:, t_idx]))
            if len(np.unique(y_te[:, t_idx])) == 2
            else 0.5
        )
        conformal = SplitConformalClassifier(alpha=alpha, std_threshold=0.15).fit(
            cal_probs[:, t_idx], y_cal[:, t_idx]
        )
        combined_std = np.maximum(ens_stds[:, t_idx], mc_stds[:, t_idx])
        decisions = conformal.predict_decisions(ens_probs[:, t_idx], combined_std)
        audit = conformal.evaluate(y_te[:, t_idx], decisions)
        task_metrics[task_name] = {
            "roc_auc": round(auc, 4),
            "mc_mean_std": round(float(mc_stds[:, t_idx].mean()), 4),
            "conformal": audit.model_dump(),
        }

    # Survival models (LinearCoxBaseline vs DeepSurvNet)
    cox_res, _ = train_survival_model(
        LinearCoxBaseline(x_tab_tr.shape[1]),
        x_tab_tr,
        splits.train_df["duration_days"].to_numpy(dtype=float),
        splits.train_df["event_observed"].to_numpy(dtype=int),
        x_tab_te,
        splits.test_df["duration_days"].to_numpy(dtype=float),
        splits.test_df["event_observed"].to_numpy(dtype=int),
        model_name="linear_cox",
        seed=cfg.seed,
    )
    deepsurv_res, _ = train_survival_model(
        DeepSurvNet(x_tab_tr.shape[1]),
        x_tab_tr,
        splits.train_df["duration_days"].to_numpy(dtype=float),
        splits.train_df["event_observed"].to_numpy(dtype=int),
        x_tab_te,
        splits.test_df["duration_days"].to_numpy(dtype=float),
        splits.test_df["event_observed"].to_numpy(dtype=int),
        model_name="deepsurv",
        seed=cfg.seed,
    )

    summary = {
        "n_patients": n_patients,
        "seq_len": seq_len,
        "ensemble_size": ensemble_size,
        "multitask": task_metrics,
        "survival": [cox_res.model_dump(), deepsurv_res.model_dump()],
        "mc_mean_prob_cvd": round(float(mc_probs[:, 2].mean()), 4),
    }

    (out_dir / "deep_benchmark.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Log scalar summary to local MLflow (no slow pip env scanning)
    registry = MLflowRegistryClient(
        f"sqlite:///{(out_dir / 'mlflow_phase4.db').resolve().as_posix()}"
    )
    flat_metrics = {f"auroc_{k}": float(v["roc_auc"]) for k, v in task_metrics.items()} | {
        "c_index_linear_cox": cox_res.test_c_index,
        "c_index_deepsurv": deepsurv_res.test_c_index,
        "cvd_conformal_coverage": float(task_metrics["cvd"]["conformal"]["empirical_coverage"]),
        "cvd_deferral_rate": float(task_metrics["cvd"]["conformal"]["deferral_rate"]),
    }
    registry.log_sklearn_run(
        experiment_name=cfg.experiment_name,
        run_name=cfg.run_name,
        params={"n_patients": n_patients, "epochs": epochs, "alpha": alpha},
        metrics=flat_metrics,
        model=scaler,
    )
    return summary


def main() -> int:
    """CLI entrypoint for `python -m vitalsense.models.train_deep`."""
    parser = argparse.ArgumentParser(description="Run VitalSense Phase 4 deep smoke training.")
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()
    summary = run_deep_pipeline(output_dir=args.output_dir)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
