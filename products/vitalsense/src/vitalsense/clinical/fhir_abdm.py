"""FHIR R4 Bundle export/import and ABDM/ABHA-compatible mock adapter (no live integration)."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field

from platform_core.data_contracts import VITALSENSE_DISCLAIMER, VitalReading

_ABHA_RE = re.compile(r"^\d{2}-\d{4}-\d{4}-\d{4}$")


class ABDMHealthRecordMock(BaseModel):
    """Mock ABDM/ABHA-compatible data envelope (explicitly non-production)."""

    abha_number_mock: str = Field(pattern=r"^\d{2}-\d{4}-\d{4}-\d{4}$")
    patient_id: str
    consent_artifact_id: str
    care_context_ref: str
    integration_mode: str = "MOCK_ONLY_NO_ABDM_SANDBOX_INTEGRATION"
    disclaimer: str = VITALSENSE_DISCLAIMER


def export_fhir_r4_bundle(
    *,
    patient_id: str,
    sex: str,
    age_years: int,
    vitals: VitalReading,
    risk_probability: float,
    triage_level: str,
) -> dict[str, Any]:
    """Export Patient, Observation (LOINC), and RiskAssessment resources in an R4 Bundle."""
    entries: list[dict[str, Any]] = [
        {
            "resource": {
                "resourceType": "Patient",
                "id": patient_id,
                "gender": sex if sex in {"male", "female", "other"} else "unknown",
                "extension": [
                    {
                        "url": "https://vitalsense.local/fhir/age-years",
                        "valueInteger": age_years,
                    }
                ],
            }
        }
    ]

    loinc_map = [
        ("systolic_bp_mmhg", "8480-6", "Systolic blood pressure", "mmHg"),
        ("diastolic_bp_mmhg", "8462-4", "Diastolic blood pressure", "mmHg"),
        ("glucose_mg_dl", "2339-0", "Glucose [Mass/volume] in Blood", "mg/dL"),
        ("heart_rate_bpm", "8867-4", "Heart rate", "/min"),
        ("spo2_pct", "59408-5", "Oxygen saturation in Arterial blood", "%"),
    ]
    for attr, code, display, unit in loinc_map:
        val = getattr(vitals, attr)
        if val is not None:
            entries.append(
                {
                    "resource": {
                        "resourceType": "Observation",
                        "status": "final",
                        "code": {
                            "coding": [
                                {"system": "http://loinc.org", "code": code, "display": display}
                            ]
                        },
                        "subject": {"reference": f"Patient/{patient_id}"},
                        "effectiveDateTime": vitals.recorded_at.isoformat(),
                        "valueQuantity": {"value": float(val), "unit": unit},
                    }
                }
            )

    entries.append(
        {
            "resource": {
                "resourceType": "RiskAssessment",
                "status": "preliminary",
                "subject": {"reference": f"Patient/{patient_id}"},
                "occurrenceDateTime": datetime.now(UTC).isoformat(),
                "prediction": [
                    {
                        "outcome": {"text": f"chronic_risk_triage_{triage_level}"},
                        "probabilityDecimal": round(float(risk_probability), 4),
                    }
                ],
                "note": [{"text": VITALSENSE_DISCLAIMER}],
            }
        }
    )

    return {
        "resourceType": "Bundle",
        "type": "collection",
        "timestamp": datetime.now(UTC).isoformat(),
        "entry": entries,
    }


def import_fhir_r4_bundle(bundle: dict[str, Any]) -> VitalReading:
    """Parse an R4 Bundle back into a validated `VitalReading` DTO."""
    if bundle.get("resourceType") != "Bundle":
        raise ValueError("Expected FHIR resourceType='Bundle'")

    patient_id = "unknown"
    recorded_at = datetime.now(UTC)
    fields: dict[str, float] = {}
    code_to_attr = {
        "8480-6": "systolic_bp_mmhg",
        "8462-4": "diastolic_bp_mmhg",
        "2339-0": "glucose_mg_dl",
        "8867-4": "heart_rate_bpm",
        "59408-5": "spo2_pct",
    }

    for entry in bundle.get("entry", []):
        res = entry.get("resource", {})
        rtype = res.get("resourceType")
        if rtype == "Patient":
            patient_id = str(res.get("id", patient_id))
        elif rtype == "Observation":
            codings = res.get("code", {}).get("coding", [])
            code = str(codings[0].get("code")) if codings else ""
            if code in code_to_attr:
                val = res.get("valueQuantity", {}).get("value")
                if val is not None:
                    fields[code_to_attr[code]] = float(val)
            if res.get("effectiveDateTime"):
                recorded_at = datetime.fromisoformat(str(res["effectiveDateTime"]))

    return VitalReading.model_validate(
        {"patient_id": patient_id, "recorded_at": recorded_at, **fields}
    )


def build_abdm_mock_record(
    *,
    patient_id: str,
    abha_number_mock: str,
    consent_artifact_id: str = "CONSENT-MOCK-001",
) -> ABDMHealthRecordMock:
    """Validate and construct a mock ABDM/ABHA health-context envelope."""
    if not _ABHA_RE.match(abha_number_mock):
        raise ValueError("Mock ABHA ID must follow XX-XXXX-XXXX-XXXX format")
    return ABDMHealthRecordMock(
        abha_number_mock=abha_number_mock,
        patient_id=patient_id,
        consent_artifact_id=consent_artifact_id,
        care_context_ref=f"VITALSENSE-{patient_id}",
    )
