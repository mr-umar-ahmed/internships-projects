"""Tests for Phase 9 PriceMind FastAPI quote, approvals, shadow logs, and A/B endpoints."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from platform_core.serving import AuthConfig, Role, create_access_token
from platform_core.serving.gateway import create_platform_gateway


def test_pricemind_api_quote_approvals_shadow_and_ab(tmp_path: Path) -> None:
    secret = "phase9-pricemind-jwt-secret-key-2026"  # noqa: S105
    app = create_platform_gateway(
        database_url=f"sqlite:///{(tmp_path / 'pm_api.db').as_posix()}",
        auth_config=AuthConfig(secret_key=secret),
    )
    client = TestClient(app)

    seller_tok = create_access_token(subject="seller-1", role=Role.SELLER, secret_key=secret)
    patient_tok = create_access_token(subject="pat-1", role=Role.PATIENT, secret_key=secret)

    quote_payload = {
        "event": {
            "event_id": "evt-900",
            "timestamp": datetime.now(UTC).isoformat(),
            "sku_id": "SKU-DIWALI-1",
            "category": "electronics",
            "base_cost": 500.0,
            "mrp_cap": 1200.0,
            "current_price": 800.0,
            "competitor_price": 900.0,
            "inventory_on_hand": 10,
            "seasonality_tag": "diwali_peak",
        },
        "competitor_history": [820.0, 830.0, 825.0, 835.0, 840.0],
        "shadow_candidate_price": 910.0,
    }

    # Patient forbidden on Seller API -> 403
    assert (
        client.post(
            "/api/v1/pricemind/quote",
            json=quote_payload,
            headers={"Authorization": f"Bearer {patient_tok}"},
        ).status_code
        == 403
    )

    q_resp = client.post(
        "/api/v1/pricemind/quote",
        json=quote_payload,
        headers={"Authorization": f"Bearer {seller_tok}"},
    )
    assert q_resp.status_code == 200
    q_data = q_resp.json()
    assert len(q_data["elasticity_curve"]) == 9
    assert q_data["guardrails"]["requires_human_approval"] is True

    # Approvals & Shadow logs persisted
    app_list = client.get(
        "/api/v1/pricemind/approvals", headers={"Authorization": f"Bearer {seller_tok}"}
    )
    assert app_list.status_code == 200
    assert len(app_list.json()["approvals"]) == 1

    dec = client.post(
        "/api/v1/pricemind/approvals/prop-evt-900/decide",
        json={"decision": "approved", "reason": "Confirmed Diwali demand"},
        headers={"Authorization": f"Bearer {seller_tok}"},
    )
    assert dec.status_code == 200
    assert dec.json()["status"] == "approved"

    shadows = client.get(
        "/api/v1/pricemind/shadow-logs", headers={"Authorization": f"Bearer {seller_tok}"}
    )
    assert shadows.status_code == 200
    assert len(shadows.json()["shadow_logs"]) == 1

    ab_resp = client.post(
        "/api/v1/pricemind/experiments/evaluate",
        json={
            "y_post": [100, 105, 112, 118, 98, 104, 116, 120],
            "x_pre": [98, 101, 100, 104, 97, 102, 101, 103],
            "treatment": [0, 0, 1, 1, 0, 0, 1, 1],
            "target_n_per_arm": 100,
        },
        headers={"Authorization": f"Bearer {seller_tok}"},
    )
    assert ab_resp.status_code == 200
    assert ab_resp.json()["variance_reduction_pct"] > 0
