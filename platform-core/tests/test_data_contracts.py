"""Unit tests for platform-core data contracts (Pydantic + Pandera)."""

from __future__ import annotations

from datetime import UTC, datetime

import pandas as pd
import pytest
from pydantic import ValidationError

from platform_core.data_contracts import (
    CKD_SCHEMA,
    HEART_DISEASE_SCHEMA,
    LAB_SLOT_PRICING_SCHEMA,
    M5_DEMAND_SCHEMA,
    MARKET_TRAJECTORY_SCHEMA,
    OLIST_ORDER_ITEM_SCHEMA,
    PIMA_DIABETES_SCHEMA,
    PROHIBITED_CLINICAL_PRICING_FIELDS,
    PROHIBITED_PRICING_ATTRIBUTES,
    RETAILROCKET_EVENT_SCHEMA,
    STROKE_SCHEMA,
    VITALS_TIMESERIES_SCHEMA,
    ClinicalAssessmentRequest,
    ContractValidationError,
    LabSlotPricingRequest,
    PriceRecommendation,
    PricingContextEvent,
    VitalReading,
    reject_prohibited_columns,
    validate_dataframe,
)


def test_vital_reading_valid_and_bp_order_enforced() -> None:
    now = datetime.now(UTC)
    valid = VitalReading(
        patient_id="pat-001",
        recorded_at=now,
        systolic_bp_mmhg=120.0,
        diastolic_bp_mmhg=80.0,
        heart_rate_bpm=72.0,
        spo2_pct=98.0,
        glucose_mg_dl=95.0,
        sleep_hours=7.5,
        steps_count=8200,
    )
    assert valid.systolic_bp_mmhg == 120.0

    with pytest.raises(ValidationError, match="systolic_bp_mmhg"):
        VitalReading(
            patient_id="pat-001",
            recorded_at=now,
            systolic_bp_mmhg=80.0,
            diastolic_bp_mmhg=90.0,
        )


def test_clinical_assessment_requires_explicit_consent() -> None:
    with pytest.raises(ValidationError, match="consent_granted"):
        ClinicalAssessmentRequest(
            patient_id="pat-002",
            age_years=45,
            sex="female",
            consent_granted=False,
        )

    req = ClinicalAssessmentRequest(
        patient_id="pat-002",
        age_years=45,
        sex="female",
        consent_granted=True,
    )
    assert req.disclaimer_acknowledged is True


def test_pricing_context_enforces_mrp_cap_and_rejects_extra() -> None:
    now = datetime.now(UTC)
    event = PricingContextEvent(
        event_id="evt-1",
        timestamp=now,
        sku_id="sku-101",
        category="electronics",
        base_cost=400.0,
        mrp_cap=999.0,
        current_price=799.0,
        competitor_price=810.0,
        inventory_on_hand=25,
        days_to_expiry=None,
        seasonality_tag="diwali_peak",
    )
    assert event.current_price == 799.0

    with pytest.raises(ValidationError, match="mrp_cap"):
        PricingContextEvent(
            event_id="evt-2",
            timestamp=now,
            sku_id="sku-101",
            category="electronics",
            base_cost=400.0,
            mrp_cap=999.0,
            current_price=1050.0,
            inventory_on_hand=10,
        )

    with pytest.raises(ValidationError, match="mrp_cap"):
        PricingContextEvent(
            event_id="evt-3",
            timestamp=now,
            sku_id="sku-101",
            category="electronics",
            base_cost=1200.0,
            mrp_cap=999.0,
            current_price=999.0,
            inventory_on_hand=10,
        )

    with pytest.raises(ValidationError):
        PricingContextEvent(
            event_id="evt-4",
            timestamp=now,
            sku_id="sku-101",
            category="electronics",
            base_cost=400.0,
            mrp_cap=999.0,
            current_price=799.0,
            inventory_on_hand=10,
            pincode="560001",  # type: ignore[call-arg]
        )


def test_price_recommendation_bounds() -> None:
    rec = PriceRecommendation(
        sku_id="sku-1",
        recommended_price=550.0,
        lower_bound=500.0,
        upper_bound=600.0,
        policy_name="ppo_v1",
        explanation_drivers={"demand": 0.4},
    )
    assert rec.recommended_price == 550.0

    with pytest.raises(ValidationError, match="lower_bound"):
        PriceRecommendation(
            sku_id="sku-1",
            recommended_price=450.0,
            lower_bound=500.0,
            upper_bound=600.0,
            policy_name="ppo_v1",
        )


def test_lab_slot_pricing_rejects_clinical_fields() -> None:
    now = datetime.now(UTC)
    req = LabSlotPricingRequest(
        slot_id="slot-morning-07",
        test_package_code="CBC_LIPID_BUNDLE",
        slot_start_utc=now,
        slot_utilization_ratio=0.35,
        is_bundle=True,
        bundle_size=2,
        reagent_days_to_expiry=12,
        base_price_inr=850.0,
        mrp_cap_inr=1200.0,
    )
    assert req.is_bundle is True

    with pytest.raises(ValidationError, match="mrp_cap_inr"):
        LabSlotPricingRequest(
            slot_id="slot-morning-07",
            test_package_code="CBC",
            slot_start_utc=now,
            slot_utilization_ratio=0.5,
            base_price_inr=1500.0,
            mrp_cap_inr=1200.0,
        )

    with pytest.raises(ValidationError):
        LabSlotPricingRequest(
            slot_id="slot-morning-07",
            test_package_code="CBC",
            slot_start_utc=now,
            slot_utilization_ratio=0.5,
            base_price_inr=500.0,
            mrp_cap_inr=1200.0,
            urgency="high",  # type: ignore[call-arg]
        )


def test_validate_dataframe_report_and_raise() -> None:
    valid_df = pd.DataFrame(
        [
            {
                "Pregnancies": 2,
                "Glucose": 110.0,
                "BloodPressure": 72.0,
                "SkinThickness": 24.0,
                "Insulin": 80.0,
                "BMI": 26.4,
                "DiabetesPedigreeFunction": 0.45,
                "Age": 34,
                "Outcome": 0,
            }
        ]
    )
    ok_report = validate_dataframe(valid_df, PIMA_DIABETES_SCHEMA, "pima_test")
    assert ok_report.valid is True
    assert ok_report.error_count == 0

    invalid_df = valid_df.copy()
    invalid_df.loc[0, "Outcome"] = 9
    bad_report = validate_dataframe(invalid_df, PIMA_DIABETES_SCHEMA, "pima_test")
    assert bad_report.valid is False
    assert bad_report.error_count >= 1

    with pytest.raises(ContractValidationError, match="pima_test"):
        validate_dataframe(invalid_df, PIMA_DIABETES_SCHEMA, "pima_test", raise_on_error=True)


def test_reject_prohibited_columns() -> None:
    df = pd.DataFrame([{"sku_id": "1", "Pincode": "560001"}])
    with pytest.raises(ContractValidationError, match="Pincode"):
        reject_prohibited_columns(df.columns, PROHIBITED_PRICING_ATTRIBUTES, "pricemind_features")

    lab_df = pd.DataFrame([{"slot_id": "1", "clinical_urgency": "urgent"}])
    with pytest.raises(ContractValidationError, match="clinical_urgency"):
        reject_prohibited_columns(lab_df.columns, PROHIBITED_CLINICAL_PRICING_FIELDS, "lab_pricing")

    clean_df = pd.DataFrame([{"sku_id": "1", "category": "books"}])
    reject_prohibited_columns(clean_df.columns, PROHIBITED_PRICING_ATTRIBUTES, "pricemind_features")


def test_additional_pandera_schemas_smoke() -> None:
    heart_df = pd.DataFrame(
        [
            {
                "age": 54.0,
                "sex": 1,
                "chest_pain_type": 2,
                "resting_bp": 130.0,
                "serum_cholesterol": 240.0,
                "fasting_blood_sugar": 0,
                "resting_ecg": 1,
                "max_heart_rate": 150.0,
                "exercise_induced_angina": 0,
                "oldpeak": 1.2,
                "st_slope": 2,
                "major_vessels": 0.0,
                "thal": 3.0,
                "target": 1,
            }
        ]
    )
    assert validate_dataframe(heart_df, HEART_DISEASE_SCHEMA, "heart").valid

    ckd_df = pd.DataFrame(
        [
            {
                "age": 48.0,
                "bp": 80.0,
                "bgr": 121.0,
                "bu": 36.0,
                "sc": 1.2,
                "hemo": 15.4,
                "htn": 1,
                "dm": 1,
                "target": 1,
            }
        ]
    )
    assert validate_dataframe(ckd_df, CKD_SCHEMA, "ckd").valid

    stroke_df = pd.DataFrame(
        [
            {
                "gender": "Male",
                "age": 67.0,
                "hypertension": 0,
                "heart_disease": 1,
                "avg_glucose_level": 228.69,
                "bmi": 36.6,
                "smoking_status": "formerly smoked",
                "stroke": 1,
            }
        ]
    )
    assert validate_dataframe(stroke_df, STROKE_SCHEMA, "stroke").valid

    ts_df = pd.DataFrame([{"patient_id": "p1", "step_idx": 0, "heart_rate_bpm": 70.0}])
    assert validate_dataframe(ts_df, VITALS_TIMESERIES_SCHEMA, "ts").valid

    olist_df = pd.DataFrame(
        [
            {
                "order_id": "o1",
                "product_id": "p1",
                "category": "health_beauty",
                "price": 120.0,
                "freight_value": 15.0,
                "order_purchase_timestamp": "2024-01-01T10:00:00Z",
                "delivery_delay_days": -1.0,
            }
        ]
    )
    assert validate_dataframe(olist_df, OLIST_ORDER_ITEM_SCHEMA, "olist").valid

    m5_df = pd.DataFrame(
        [
            {
                "item_id": "FOODS_1_001",
                "store_id": "CA_1",
                "cat_id": "FOODS",
                "date": "2024-01-01",
                "sell_price": 4.5,
                "sales_units": 12,
                "is_event_day": 0,
            }
        ]
    )
    assert validate_dataframe(m5_df, M5_DEMAND_SCHEMA, "m5").valid

    rr_df = pd.DataFrame(
        [
            {
                "timestamp_ms": 1700000000000,
                "visitor_id": "v1",
                "event": "view",
                "item_id": "i1",
            }
        ]
    )
    assert validate_dataframe(rr_df, RETAILROCKET_EVENT_SCHEMA, "retailrocket").valid

    traj_df = pd.DataFrame(
        [
            {
                "step": 0,
                "sku_id": "sku-1",
                "price": 99.0,
                "competitor_price": 102.0,
                "demand_units": 5,
                "inventory_on_hand": 50,
                "reward": 120.0,
                "propensity": 0.5,
            }
        ]
    )
    assert validate_dataframe(traj_df, MARKET_TRAJECTORY_SCHEMA, "trajectory").valid

    lab_df = pd.DataFrame(
        [
            {
                "slot_id": "s1",
                "test_package_code": "THYROID",
                "hour_of_day": 14,
                "slot_utilization_ratio": 0.25,
                "is_bundle": 0,
                "reagent_days_to_expiry": 10,
                "base_price_inr": 450.0,
                "mrp_cap_inr": 600.0,
            }
        ]
    )
    assert validate_dataframe(lab_df, LAB_SLOT_PRICING_SCHEMA, "lab").valid
