"""Tests for Phase 4 VitalSense deep multi-task, survival, simulator, and conformal deferral."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
import torch

from vitalsense.data.vitals_simulator import (
    VITAL_CHANNELS,
    VitalsSimulatorConfig,
    build_masked_sequence_tensor,
    simulate_longitudinal_cohort,
)
from vitalsense.models.deep import (
    MultiTaskRiskNet,
    compute_multitask_loss,
)
from vitalsense.models.survival import (
    DeepSurvNet,
    LinearCoxBaseline,
    concordance_index,
    cox_partial_likelihood_loss,
    train_survival_model,
)
from vitalsense.models.train_deep import main as train_deep_main
from vitalsense.models.train_deep import run_deep_pipeline
from vitalsense.models.uncertainty import (
    DEFERRAL_MESSAGE,
    DeepEnsemblePredictor,
    SplitConformalClassifier,
    mc_dropout_predict,
)


def test_vitals_simulator_missingness_drift_and_mask_tensor() -> None:
    cfg = VitalsSimulatorConfig(
        n_patients=30,
        seq_len=10,
        mcar_missing_rate=0.15,
        sensor_drift_per_step=0.5,
        seed=42,
    )
    tab_df, vitals_df = simulate_longitudinal_cohort(cfg)
    assert len(tab_df) == 30
    assert len(vitals_df) == 300
    assert vitals_df[VITAL_CHANNELS].isna().sum().sum() > 0

    tensor = build_masked_sequence_tensor(
        vitals_df, tab_df["patient_id"].astype(str).tolist(), seq_len=10
    )
    assert tensor.shape == (30, 10, 2 * len(VITAL_CHANNELS))
    # Binary mask channels sit in the second half of axis -1
    mask_slice = tensor[:, :, len(VITAL_CHANNELS) :]
    assert set(np.unique(mask_slice)).issubset({0.0, 1.0})


def test_multitask_net_forward_backward_and_todo_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    model = MultiTaskRiskNet(num_tab_features=5, num_seq_channels=14, num_tasks=4, d_model=16)
    x_tab = torch.randn(8, 5)
    x_seq = torch.randn(8, 10, 14)
    y = torch.randint(0, 2, (8, 4)).float()

    logits = model(x_tab, x_seq)
    assert logits.shape == (8, 4)

    loss = compute_multitask_loss(logits, y, model.task_log_vars)
    loss.backward()
    assert torch.isfinite(loss)

    loss_plain = compute_multitask_loss(logits.detach(), y, None)
    assert torch.isfinite(loss_plain)

    monkeypatch.setenv("USE_REFERENCE_LOSSES", "0")
    with pytest.raises(NotImplementedError, match="TODO"):
        compute_multitask_loss(logits.detach(), y)


def test_survival_c_index_and_models(monkeypatch: pytest.MonkeyPatch) -> None:
    durations = np.array([10.0, 20.0, 30.0, 40.0, 50.0])
    events = np.array([1, 1, 1, 0, 1])
    perfect_risk = np.array([5.0, 4.0, 3.0, 1.0, 0.5])
    assert concordance_index(durations, events, perfect_risk) == 1.0
    assert concordance_index(durations, np.zeros_like(events), perfect_risk) == 0.5

    rng = np.random.default_rng(7)
    x = rng.normal(size=(80, 4)).astype(np.float32)
    true_risk = 1.4 * x[:, 0] - 0.9 * x[:, 1]
    d = rng.exponential(scale=100.0 / np.exp(np.clip(true_risk, -2, 2)))
    e = rng.binomial(1, 0.8, size=80)

    cox_res, _ = train_survival_model(
        LinearCoxBaseline(4),
        x[:60],
        d[:60],
        e[:60],
        x[60:],
        d[60:],
        e[60:],
        model_name="linear_cox",
        epochs=20,
    )
    ds_res, _ = train_survival_model(
        DeepSurvNet(4),
        x[:60],
        d[:60],
        e[:60],
        x[60:],
        d[60:],
        e[60:],
        model_name="deepsurv",
        epochs=20,
    )
    assert cox_res.test_c_index > 0.55
    assert ds_res.test_c_index > 0.55

    monkeypatch.setenv("USE_REFERENCE_LOSSES", "0")
    with pytest.raises(NotImplementedError, match="TODO"):
        cox_partial_likelihood_loss(torch.zeros(4), torch.ones(4), torch.ones(4))


def test_mc_dropout_ensemble_and_conformal_deferral() -> None:
    m1 = MultiTaskRiskNet(num_tab_features=5, num_seq_channels=14, num_tasks=4, d_model=16)
    m2 = MultiTaskRiskNet(num_tab_features=5, num_seq_channels=14, num_tasks=4, d_model=16)
    x_tab = torch.randn(12, 5)
    x_seq = torch.randn(12, 8, 14)

    mc_mean, mc_std = mc_dropout_predict(m1, x_tab, x_seq, n_samples=6)
    assert mc_mean.shape == (12, 4)
    assert float(mc_std.mean()) >= 0.0

    ens = DeepEnsemblePredictor([m1, m2])
    ens_mean, ens_std = ens.predict_proba_with_uncertainty(x_tab, x_seq)
    assert ens_mean.shape == (12, 4)
    assert ens_std.shape == (12, 4)

    # Conformal deferral test: ambiguous ~0.5 probs or high std must trigger clinician deferral
    cal_p = np.array([0.05, 0.1, 0.15, 0.85, 0.9, 0.95, 0.2, 0.8, 0.1, 0.9])
    cal_y = np.array([0, 0, 0, 1, 1, 1, 0, 1, 0, 1])
    conformal = SplitConformalClassifier(alpha=0.10, std_threshold=0.12).fit(cal_p, cal_y)

    decisions = conformal.predict_decisions(
        probs=np.array([0.05, 0.50, 0.95]),
        uncertainty_stds=np.array([0.02, 0.02, 0.25]),
    )
    assert decisions[0].defer_to_clinician is False
    assert decisions[1].defer_to_clinician is True
    assert decisions[1].message == DEFERRAL_MESSAGE
    assert decisions[2].defer_to_clinician is True  # High epistemic std triggers deferral

    summary = conformal.evaluate(np.array([0, 1, 1]), decisions)
    assert summary.target_coverage == 0.9
    assert 0.0 <= summary.deferral_rate <= 1.0


def test_run_deep_pipeline_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    summary = run_deep_pipeline(
        output_dir=tmp_path,
        overrides=["n_patients=60", "seq_len=8", "epochs=4", "ensemble_size=2"],
    )
    assert (tmp_path / "deep_benchmark.json").exists()
    assert set(summary["multitask"].keys()) == {"diabetes", "hypertension", "cvd", "ckd"}
    assert len(summary["survival"]) == 2

    monkeypatch.setattr(sys, "argv", ["train_deep", "--output-dir", str(tmp_path)])
    assert train_deep_main() == 0
