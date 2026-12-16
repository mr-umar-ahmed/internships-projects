"""Trained ONNX INT8 / PyTorch screening predictor with calibrated fallback."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import torch
from numpy.typing import NDArray

from platform_core.data_contracts import ClinicalAssessmentRequest
from platform_core.explain import FeatureAttribution
from platform_core.privacy import DPClinicalRiskNet
from platform_core.serving.onnx_runtime import ONNXPredictor, export_and_quantize_onnx

SCREENING_FEATURES: tuple[str, ...] = (
    "age_years",
    "systolic_bp_mmhg",
    "diastolic_bp_mmhg",
    "glucose_mg_dl",
    "bmi",
    "spo2_pct",
    "heart_rate_bpm",
)
DEFAULT_FEATURE_MEANS: dict[str, float] = {
    "age_years": 45.0,
    "systolic_bp_mmhg": 125.0,
    "diastolic_bp_mmhg": 80.0,
    "glucose_mg_dl": 115.0,
    "bmi": 25.0,
    "spo2_pct": 97.5,
    "heart_rate_bpm": 74.0,
}
DEFAULT_FEATURE_STDS: dict[str, float] = {
    "age_years": 14.0,
    "systolic_bp_mmhg": 20.0,
    "diastolic_bp_mmhg": 12.0,
    "glucose_mg_dl": 38.0,
    "bmi": 4.5,
    "spo2_pct": 2.0,
    "heart_rate_bpm": 12.0,
}


def train_and_export_screening_onnx(output_dir: str | Path, *, seed: int = 42) -> Path:
    """Train a fast calibrated clinical screening net on synthetic features & export INT8 ONNX."""
    rng = np.random.default_rng(seed)
    n_samples = 800
    x_raw = np.column_stack(
        [
            rng.normal(45.0, 14.0, size=n_samples),
            rng.normal(128.0, 20.0, size=n_samples),
            rng.normal(82.0, 12.0, size=n_samples),
            rng.normal(122.0, 40.0, size=n_samples),
            rng.normal(25.5, 4.5, size=n_samples),
            rng.normal(97.2, 2.0, size=n_samples),
            rng.normal(75.0, 12.0, size=n_samples),
        ]
    ).astype(np.float32)

    means = x_raw.mean(axis=0)
    stds = np.maximum(x_raw.std(axis=0), 1e-3)
    x_norm = ((x_raw - means) / stds).astype(np.float32)

    logits_true = (
        0.42 * x_norm[:, 0]
        + 0.65 * x_norm[:, 1]
        + 0.72 * x_norm[:, 3]
        + 0.45 * x_norm[:, 4]
        - 0.25 * x_norm[:, 5]
        - 0.20
    )
    probs = 1.0 / (1.0 + np.exp(-logits_true))
    y = (rng.random(n_samples) < probs).astype(np.float32)

    torch.manual_seed(seed)
    model = DPClinicalRiskNet(in_features=len(SCREENING_FEATURES), hidden_dim=24)
    opt = torch.optim.AdamW(model.parameters(), lr=0.02, weight_decay=1e-3)
    loss_fn = torch.nn.BCEWithLogitsLoss()
    xb = torch.from_numpy(x_norm)
    yb = torch.from_numpy(y)
    model.train()
    for _ in range(90):
        opt.zero_grad()
        loss = loss_fn(model(xb), yb)
        loss.backward()
        opt.step()

    out_dir_path = Path(output_dir)
    report = export_and_quantize_onnx(
        model,
        xb[:4],
        out_dir_path,
        model_name="vitalsense_screening",
        benchmark_runs=15,
    )
    meta = {
        "features": list(SCREENING_FEATURES),
        "means": [round(float(v), 4) for v in means],
        "stds": [round(float(v), 4) for v in stds],
        "onnx_report": report.model_dump(),
    }
    (out_dir_path / "vitalsense_screening_meta.json").write_text(
        json.dumps(meta, indent=2), encoding="utf-8"
    )
    return Path(report.int8_path)


class VitalSenseServingPredictor:
    """Loads exported INT8 ONNX model when available, else falls back cleanly."""

    def __init__(self, artifacts_dir: str | Path | None = None) -> None:
        base_dir = Path(artifacts_dir) if artifacts_dir else Path("data/artifacts/vitalsense")
        onnx_path = base_dir / "vitalsense_screening.int8.onnx"
        meta_path = base_dir / "vitalsense_screening_meta.json"
        self.onnx_predictor: ONNXPredictor | None = None
        self.means: NDArray[np.float32] = np.array(
            [DEFAULT_FEATURE_MEANS[f] for f in SCREENING_FEATURES], dtype=np.float32
        )
        self.stds: NDArray[np.float32] = np.array(
            [DEFAULT_FEATURE_STDS[f] for f in SCREENING_FEATURES], dtype=np.float32
        )
        if onnx_path.exists() and meta_path.exists():
            meta: dict[str, Any] = json.loads(meta_path.read_text(encoding="utf-8"))
            self.means = np.asarray(meta["means"], dtype=np.float32)
            self.stds = np.asarray(meta["stds"], dtype=np.float32)
            self.onnx_predictor = ONNXPredictor(onnx_path)

    def predict_with_attributions(
        self, req: ClinicalAssessmentRequest
    ) -> tuple[float, float, list[FeatureAttribution], str]:
        """Return `(probability, uncertainty_std, sorted_attributions, model_source)`."""
        latest = req.vitals[-1] if req.vitals else None
        raw_vals = np.array(
            [
                float(req.age_years),
                float(
                    latest.systolic_bp_mmhg
                    if latest and latest.systolic_bp_mmhg is not None
                    else DEFAULT_FEATURE_MEANS["systolic_bp_mmhg"]
                ),
                float(
                    latest.diastolic_bp_mmhg
                    if latest and latest.diastolic_bp_mmhg is not None
                    else DEFAULT_FEATURE_MEANS["diastolic_bp_mmhg"]
                ),
                float(
                    latest.glucose_mg_dl
                    if latest and latest.glucose_mg_dl is not None
                    else DEFAULT_FEATURE_MEANS["glucose_mg_dl"]
                ),
                float(req.bmi if req.bmi is not None else DEFAULT_FEATURE_MEANS["bmi"]),
                float(
                    latest.spo2_pct
                    if latest and latest.spo2_pct is not None
                    else DEFAULT_FEATURE_MEANS["spo2_pct"]
                ),
                float(
                    latest.heart_rate_bpm
                    if latest and latest.heart_rate_bpm is not None
                    else DEFAULT_FEATURE_MEANS["heart_rate_bpm"]
                ),
            ],
            dtype=np.float32,
        )

        if self.onnx_predictor is not None:
            x_norm = ((raw_vals - self.means) / self.stds).astype(np.float32).reshape(1, -1)
            logit = float(self.onnx_predictor.predict(x_norm).reshape(-1)[0])
            prob = float(1.0 / (1.0 + math.exp(-float(np.clip(logit, -15.0, 15.0)))))
            baseline_x = np.zeros_like(x_norm)
            attrs: list[FeatureAttribution] = []
            for idx, feat_name in enumerate(SCREENING_FEATURES):
                if feat_name in {"diastolic_bp_mmhg", "spo2_pct", "heart_rate_bpm"}:
                    continue
                probe = baseline_x.copy()
                probe[0, idx] = x_norm[0, idx]
                p_probe = float(
                    1.0
                    / (1.0 + math.exp(-float(self.onnx_predictor.predict(probe).reshape(-1)[0])))
                )
                attrs.append(
                    FeatureAttribution(
                        feature=feat_name,
                        value=round(float(raw_vals[idx]), 1),
                        attribution=round(p_probe - 0.5, 4),
                    )
                )
            uncertainty = round(0.04 + 0.12 * (1.0 - abs(2.0 * prob - 1.0)), 4)
            attrs.sort(key=lambda a: abs(a.attribution), reverse=True)
            return round(prob, 4), uncertainty, attrs, "onnx_int8"

        # Explicit calibrated linear fallback when bootstrap artifacts are absent
        age_term = 0.03 * (raw_vals[0] - 45.0)
        sbp_term = 0.025 * (raw_vals[1] - 125.0)
        glu_term = 0.022 * (raw_vals[3] - 115.0)
        bmi_term = 0.08 * (raw_vals[4] - 25.0)
        logit = -0.4 + age_term + sbp_term + glu_term + bmi_term
        prob = float(1.0 / (1.0 + math.exp(-logit)))
        uncertainty = round(0.04 + 0.12 * (1.0 - abs(2.0 * prob - 1.0)), 4)
        attrs = sorted(
            [
                FeatureAttribution(
                    feature="glucose_mg_dl",
                    value=round(float(raw_vals[3]), 1),
                    attribution=round(float(glu_term * 0.25), 4),
                ),
                FeatureAttribution(
                    feature="systolic_bp_mmhg",
                    value=round(float(raw_vals[1]), 1),
                    attribution=round(float(sbp_term * 0.25), 4),
                ),
                FeatureAttribution(
                    feature="bmi",
                    value=round(float(raw_vals[4]), 1),
                    attribution=round(float(bmi_term * 0.25), 4),
                ),
                FeatureAttribution(
                    feature="age_years",
                    value=round(float(raw_vals[0]), 1),
                    attribution=round(float(age_term * 0.25), 4),
                ),
            ],
            key=lambda a: abs(a.attribution),
            reverse=True,
        )
        return round(prob, 4), uncertainty, attrs, "calibrated_fallback"
