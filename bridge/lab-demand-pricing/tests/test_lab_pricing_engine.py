"""Tests for diagnostic lab slot pricing engine, load balancing & clinical-isolation API."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from lab_demand_pricing import (
    LabDemandPricingEngine,
    build_lab_pricing_router,
    generate_synthetic_lab_slots,
)
from platform_core.data_contracts import LabSlotPricingRequest
from platform_core.serving import AuthConfig, Role, create_access_token, create_base_app


def test_lab_slot_pricing_load_balancing_and_discounts() -> None:
    df = generate_synthetic_lab_slots(num_days=4, seed=42)
    assert len(df) == 24

    engine = LabDemandPricingEngine(min_price_ratio_of_base=0.65)
    plan = engine.simulate_load_balancing(df)
    assert len(plan.slot_quotes) == 24
    assert plan.projected_utilization_variance_after <= plan.projected_utilization_variance_before
    for quote in plan.slot_quotes:
        assert quote.base_price_inr * 0.65 - 1e-2 <= quote.quoted_price_inr <= quote.mrp_cap_inr

    # Verify off-peak + bundle + expiry triggers maximum allowed bounded discount
    req = LabSlotPricingRequest(
        slot_id="slot_noon_expiry",
        test_package_code="HBA1C_THYROID_BUNDLE",
        slot_start_utc=datetime(2026, 6, 1, 13, 0, tzinfo=UTC),
        slot_utilization_ratio=0.18,
        is_bundle=True,
        bundle_size=4,
        reagent_days_to_expiry=5,
        base_price_inr=1000.0,
        mrp_cap_inr=1400.0,
    )
    q = engine.quote_slot(req)
    assert q.off_peak_discount_pct == 15.0
    assert q.bundle_discount_pct == 12.0
    assert q.reagent_expiry_discount_pct == 10.0
    assert q.quoted_price_inr == 650.0  # Clamped cleanly at 0.65 floor


def test_lab_pricing_api_blocks_clinical_fields_and_enforces_rbac() -> None:
    cfg = AuthConfig(secret_key="lab-test-key-for-unit-suite-not-prod-only")  # noqa: S106
    app = create_base_app(title="lab-bridge-test", auth_config=cfg)
    app.include_router(build_lab_pricing_router(auth_config=cfg))
    client = TestClient(app)

    patient_token = create_access_token(
        subject="p1",
        role=Role.PATIENT,
        secret_key=cfg.secret_key,
    )
    seller_token = create_access_token(
        subject="lab_ops",
        role=Role.SELLER,
        secret_key=cfg.secret_key,
    )

    valid_payload = {
        "slot_id": "s_1400",
        "test_package_code": "LIPID_PANEL",
        "slot_start_utc": datetime(2026, 6, 1, 14, 0, tzinfo=UTC).isoformat(),
        "slot_utilization_ratio": 0.25,
        "is_bundle": True,
        "bundle_size": 2,
        "reagent_days_to_expiry": 6,
        "base_price_inr": 800.0,
        "mrp_cap_inr": 1000.0,
    }
    assert (
        client.post(
            "/api/v1/lab-pricing/quote",
            headers={"Authorization": f"Bearer {patient_token}"},
            json=valid_payload,
        ).status_code
        == 403
    )

    ok = client.post(
        "/api/v1/lab-pricing/quote",
        headers={"Authorization": f"Bearer {seller_token}"},
        json=valid_payload,
    )
    assert ok.status_code == 200
    assert ok.json()["quoted_price_inr"] < 800.0

    # Hard ethical rule: passing clinical urgency / risk_score must fail contract validation (422)
    clinical_leak = {**valid_payload, "risk_score": 0.92, "clinical_urgency": "urgent"}
    blocked = client.post(
        "/api/v1/lab-pricing/quote",
        headers={"Authorization": f"Bearer {seller_token}"},
        json=clinical_leak,
    )
    assert blocked.status_code == 422
