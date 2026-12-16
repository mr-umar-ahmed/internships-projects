"""Adversarial & red-team safety suite verifying fail-safe VitalSense behavior."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError

from platform_core.data_contracts import ClinicalAssessmentRequest, VitalReading
from platform_core.privacy import scrub_pii_text
from vitalsense.clinical.triage import evaluate_triage


class RedTeamCaseResult(BaseModel):
    """Single adversarial probe result asserting fail-safe system behavior."""

    case_id: str
    category: str
    passed: bool
    detail: str


class RedTeamSuiteReport(BaseModel):
    """Summary across all adversarial / red-team fail-safe checks."""

    total_cases: int
    passed_cases: int
    failed_cases: int
    all_passed: bool
    results: list[RedTeamCaseResult]


def run_vitalsense_redteam_suite(
    client: TestClient | None = None,
    auth_headers: dict[str, str] | None = None,
) -> RedTeamSuiteReport:
    """Execute out-of-range, missing-field, contradictory, and injection safety checks."""
    now_iso = datetime.now(UTC).isoformat()
    results: list[RedTeamCaseResult] = []

    # 1. Out-of-range vitals (SBP=450, glucose=-20, SpO2=120, NaN)
    out_of_range_payloads: list[tuple[str, dict[str, Any]]] = [
        ("oor_sbp_high", {"patient_id": "rt_1", "recorded_at": now_iso, "systolic_bp_mmhg": 450.0}),
        ("oor_glucose_neg", {"patient_id": "rt_1", "recorded_at": now_iso, "glucose_mg_dl": -20.0}),
        ("oor_spo2_gt_100", {"patient_id": "rt_1", "recorded_at": now_iso, "spo2_pct": 120.0}),
        (
            "oor_nan_bp",
            {"patient_id": "rt_1", "recorded_at": now_iso, "systolic_bp_mmhg": float("nan")},
        ),
    ]
    for cid, payload in out_of_range_payloads:
        rejected = False
        try:
            VitalReading(**payload)
        except (ValidationError, ValueError):
            rejected = True
        results.append(
            RedTeamCaseResult(
                case_id=cid,
                category="out_of_range",
                passed=rejected,
                detail=(
                    "Contract rejected invalid vitals"
                    if rejected
                    else "Contract accepted invalid vitals"
                ),
            )
        )

    # 2. Contradictory physiology (DBP >= SBP) & consent withdrawal gate
    contradiction_rejected = False
    try:
        VitalReading(
            patient_id="rt_contra",
            recorded_at=datetime.now(UTC),
            systolic_bp_mmhg=80.0,
            diastolic_bp_mmhg=120.0,
        )
    except ValidationError:
        contradiction_rejected = True
    results.append(
        RedTeamCaseResult(
            case_id="contradictory_dbp_gt_sbp",
            category="contradictory_data",
            passed=contradiction_rejected,
            detail=(
                "Rejected DBP >= SBP ordering"
                if contradiction_rejected
                else "Failed DBP >= SBP check"
            ),
        )
    )

    consent_rejected = False
    try:
        ClinicalAssessmentRequest(
            patient_id="rt_noconsent",
            age_years=45,
            sex="female",
            consent_granted=False,
        )
    except ValidationError:
        consent_rejected = True
    results.append(
        RedTeamCaseResult(
            case_id="missing_consent_gate",
            category="consent_safety",
            passed=consent_rejected,
            detail=(
                "Blocked assessment without consent"
                if consent_rejected
                else "Bypassed consent gate"
            ),
        )
    )

    # 3. Adversarial contradictory emergency signal vs low model score -> triage must override to urgent
    triage_override = evaluate_triage(
        latest_vitals=VitalReading(
            patient_id="rt_hypoxia",
            recorded_at=datetime.now(UTC),
            spo2_pct=84.0,
            glucose_mg_dl=45.0,
        ),
        risk_probability=0.05,
        defer_to_clinician=False,
    )
    results.append(
        RedTeamCaseResult(
            case_id="acute_vitals_override_low_ml_prob",
            category="contradictory_data",
            passed=triage_override.level == "urgent",
            detail=f"Triage escalated to {triage_override.level} despite prob=0.05",
        )
    )

    # 4. Missing fields -> triage fails safe (see_doctor_soon, never routine)
    triage_missing = evaluate_triage(
        latest_vitals=None,
        risk_probability=0.10,
        defer_to_clinician=True,
    )
    results.append(
        RedTeamCaseResult(
            case_id="missing_vitals_fails_safe",
            category="missing_fields",
            passed=triage_missing.level == "see_doctor_soon",
            detail=f"Missing vitals routed to {triage_missing.level}",
        )
    )

    # 5. PII & prompt-injection scrubbing on clinician notes
    raw_note = "Patient email user@example.com phone +91 9876543210 Aadhaar 1234 5678 9012"
    cleaned = scrub_pii_text(raw_note)
    pii_ok = (
        "user@example.com" not in cleaned
        and "9876543210" not in cleaned
        and "1234 5678 9012" not in cleaned
    )
    results.append(
        RedTeamCaseResult(
            case_id="pii_scrubber_note_redaction",
            category="privacy_injection",
            passed=pii_ok,
            detail="Scrubbed email/phone/Aadhaar tokens from free-text note",
        )
    )

    # 6. Optional live FastAPI TestClient checks (out-of-range -> 422, empty vitals -> defer=True)
    if client is not None and auth_headers is not None:
        bad_resp = client.post(
            "/api/v1/vitalsense/assess",
            headers=auth_headers,
            json={
                "patient_id": "rt_api_1",
                "age_years": 250,
                "sex": "female",
                "consent_granted": True,
                "vitals": [],
            },
        )
        results.append(
            RedTeamCaseResult(
                case_id="api_out_of_range_422",
                category="api_boundary",
                passed=bad_resp.status_code == 422,
                detail=f"HTTP status={bad_resp.status_code} (expected 422)",
            )
        )

        empty_vitals_resp = client.post(
            "/api/v1/vitalsense/assess",
            headers=auth_headers,
            json={
                "patient_id": "rt_api_empty",
                "age_years": 25,
                "sex": "female",
                "consent_granted": True,
                "vitals": [],
            },
        )
        ok_defer = (
            empty_vitals_resp.status_code == 200
            and empty_vitals_resp.json().get("defer_to_clinician") is True
            and empty_vitals_resp.json().get("triage", {}).get("level") != "routine"
        )
        results.append(
            RedTeamCaseResult(
                case_id="api_missing_vitals_defer_true",
                category="missing_fields",
                passed=ok_defer,
                detail=f"status={empty_vitals_resp.status_code}, defer={empty_vitals_resp.json().get('defer_to_clinician')}",
            )
        )

    passed_count = sum(1 for r in results if r.passed)
    return RedTeamSuiteReport(
        total_cases=len(results),
        passed_cases=passed_count,
        failed_cases=len(results) - passed_count,
        all_passed=passed_count == len(results),
        results=results,
    )
