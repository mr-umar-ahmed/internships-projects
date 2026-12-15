"""Phase 11 tests: OpenTelemetry, Prometheus, Evidently drift banner, ONNX INT8 & chaos tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from fastapi.testclient import TestClient

from platform_core.monitoring import check_feature_staleness, evaluate_data_drift
from platform_core.privacy import DPClinicalRiskNet
from platform_core.serving import export_and_quantize_onnx
from platform_core.serving.gateway import create_platform_gateway


def test_observability_evidently_drift_and_degraded_banner(tmp_path: Path) -> None:
    db_file = tmp_path / "obs.db"
    app = create_platform_gateway(database_url=f"sqlite:///{db_file.as_posix()}")
    client = TestClient(app)

    token_resp = client.post(
        "/api/v1/auth/demo-token",
        json={"username": "obs_admin", "role": "admin"},
    )
    assert token_resp.status_code == 200
    headers = {"Authorization": f"Bearer {token_resp.json()['access_token']}"}

    status_before = client.get("/api/v1/monitoring/status")
    assert status_before.status_code == 200
    assert status_before.json()["any_model_degraded"] is False
    assert "X-Trace-Id" in status_before.headers
    assert "X-Request-Latency-Ms" in status_before.headers

    # Send strongly shifted glucose & systolic_bp distributions to trigger Evidently drift
    rng = np.random.default_rng(11)
    ref_rows = [
        {"systolic_bp": float(rng.normal(120, 6)), "glucose": float(rng.normal(98, 8))}
        for _ in range(40)
    ]
    cur_rows = [
        {"systolic_bp": float(rng.normal(172, 7)), "glucose": float(rng.normal(240, 12))}
        for _ in range(40)
    ]
    drift_resp = client.post(
        "/api/v1/monitoring/drift-check",
        headers=headers,
        json={
            "model_name": "vitalsense_multitask",
            "reference_rows": ref_rows,
            "current_rows": cur_rows,
            "degraded_share_threshold": 0.35,
        },
    )
    assert drift_resp.status_code == 200
    drift_body = drift_resp.json()
    assert drift_body["is_degraded"] is True
    assert "MODEL DEGRADED" in drift_body["banner_message"]

    status_after = client.get("/api/v1/monitoring/status").json()
    assert status_after["any_model_degraded"] is True
    assert "vitalsense_multitask" in status_after["degraded_models"]

    metrics_resp = client.get("/metrics")
    assert metrics_resp.status_code == 200
    assert "mlplatform_http_requests_total" in metrics_resp.text
    assert (
        'mlplatform_model_degraded_status{model_name="vitalsense_multitask"} 1.0'
        in metrics_resp.text
    )
    assert len(app.state.span_buffer.spans) > 0


def test_evidently_drift_validation_and_staleness_checks() -> None:
    ref = pd.DataFrame({"a": [1.0, 2.0, 3.0] * 10, "b": [10.0, 11.0, 12.0] * 10})
    cur_same = pd.DataFrame({"a": [1.0, 2.0, 3.0] * 10, "b": [10.0, 11.0, 12.0] * 10})
    clean = evaluate_data_drift("demo_model", ref, cur_same, degraded_share_threshold=0.5)
    assert clean.is_degraded is False
    assert clean.banner_message is None

    stale = check_feature_staleness(
        "vitalsense_vitals",
        datetime.now(UTC) - timedelta(hours=3),
        max_staleness_seconds=1800.0,
    )
    assert stale.is_stale is True
    fresh = check_feature_staleness(
        "vitalsense_vitals",
        datetime.now(UTC) - timedelta(seconds=30),
        max_staleness_seconds=1800.0,
    )
    assert fresh.is_stale is False


def test_onnx_export_quantization_and_cpu_latency(tmp_path: Path) -> None:
    model = DPClinicalRiskNet(in_features=8, hidden_dim=16)
    sample = torch.randn(4, 8, dtype=torch.float32)
    report = export_and_quantize_onnx(
        model,
        sample,
        tmp_path / "onnx_out",
        model_name="vitalsense_dp",
        benchmark_runs=25,
    )
    assert Path(report.fp32_path).exists()
    assert Path(report.int8_path).exists()
    assert report.max_abs_diff_fp32_vs_torch < 1e-4
    assert report.p50_latency_ms >= 0.0
    assert report.p95_latency_ms >= report.p50_latency_ms


def test_chaos_failure_modes_model_server_down_and_db_down(tmp_path: Path) -> None:
    db_file = tmp_path / "chaos.db"
    app = create_platform_gateway(database_url=f"sqlite:///{db_file.as_posix()}")
    client = TestClient(app)

    assert client.get("/ready").status_code == 200

    # Chaos 1: Simulate model server offline -> /ready fails closed with 503
    app.state.infra_flags["model_server_up"] = False
    assert client.get("/ready").status_code == 503
    assert client.get("/health").status_code == 200  # Liveness stays 200

    # Recover model server, Chaos 2: Dispose DB and replace file with directory to break SQLite
    app.state.infra_flags["model_server_up"] = True
    assert client.get("/ready").status_code == 200
    app.state.db_engine.dispose()
    db_file.unlink()
    db_file.mkdir()
    assert client.get("/ready").status_code == 503
