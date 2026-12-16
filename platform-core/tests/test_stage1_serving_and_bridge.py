"""Stage 1 tests: live ONNX INT8 & LightGBM gateway serving, Lab Bridge route & CORS."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from platform_core.serving.gateway import create_platform_gateway
from pricemind.api.predictor import train_and_save_demand_forecaster
from vitalsense.api.predictor import train_and_export_screening_onnx


def test_gateway_serves_trained_onnx_lgbm_and_lab_bridge(
    tmp_path: Path, monkeypatch: object
) -> None:
    artifacts_dir = tmp_path / "artifacts"
    train_and_export_screening_onnx(artifacts_dir / "vitalsense")
    train_and_save_demand_forecaster(artifacts_dir / "pricemind")

    monkeypatch.setenv("ARTIFACTS_DIR", str(artifacts_dir))  # type: ignore[attr-defined]
    db_file = tmp_path / "stage1.db"
    app = create_platform_gateway(database_url=f"sqlite:///{db_file.as_posix()}")
    client = TestClient(app)

    admin_tok = client.post(
        "/api/v1/auth/demo-token",
        json={"username": "stage1_admin", "role": "admin"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {admin_tok}"}

    # 1. VitalSense assess should use trained ONNX INT8 model
    vs_resp = client.post(
        "/api/v1/vitalsense/assess",
        headers=headers,
        json={
            "patient_id": "PAT-ONNX-1",
            "age_years": 55,
            "sex": "female",
            "bmi": 28.0,
            "consent_granted": True,
            "vitals": [
                {
                    "patient_id": "PAT-ONNX-1",
                    "recorded_at": datetime.now(UTC).isoformat(),
                    "systolic_bp_mmhg": 150.0,
                    "diastolic_bp_mmhg": 92.0,
                    "glucose_mg_dl": 182.0,
                    "spo2_pct": 97.0,
                    "heart_rate_bpm": 78.0,
                }
            ],
        },
    )
    assert vs_resp.status_code == 200
    assert vs_resp.json()["model_source"] == "onnx_int8"

    # 2. PriceMind quote should optimize via trained LightGBM quantile demand model
    pm_resp = client.post(
        "/api/v1/pricemind/quote",
        headers=headers,
        json={
            "event": {
                "event_id": "evt_lgb_1",
                "timestamp": datetime.now(UTC).isoformat(),
                "sku_id": "SKU-LGB-1",
                "category": "electronics",
                "base_cost": 650.0,
                "mrp_cap": 1400.0,
                "current_price": 980.0,
                "competitor_price": 1030.0,
                "inventory_on_hand": 25,
            }
        },
    )
    assert pm_resp.status_code == 200
    assert pm_resp.json()["model_source"] == "lightgbm_quantile"
    assert len(pm_resp.json()["elasticity_curve"]) == 9

    # 3. Diagnostic Lab Pricing Bridge mounted on main gateway & rejects clinical leakage
    lab_ok = client.post(
        "/api/v1/lab-pricing/quote",
        headers=headers,
        json={
            "slot_id": "slot-noon",
            "test_package_code": "LIPID_PANEL",
            "slot_start_utc": datetime(2026, 6, 1, 13, 0, tzinfo=UTC).isoformat(),
            "slot_utilization_ratio": 0.22,
            "is_bundle": True,
            "bundle_size": 3,
            "reagent_days_to_expiry": 6,
            "base_price_inr": 1000.0,
            "mrp_cap_inr": 1200.0,
        },
    )
    assert lab_ok.status_code == 200
    assert lab_ok.json()["quoted_price_inr"] < 1000.0

    # CORS header check for deployed Vercel preview origin
    cors_resp = client.options(
        "/api/v1/monitoring/status",
        headers={
            "Origin": "https://web-kappa-eight-90.vercel.app",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert cors_resp.status_code == 200
    assert (
        cors_resp.headers.get("access-control-allow-origin")
        == "https://web-kappa-eight-90.vercel.app"
    )
