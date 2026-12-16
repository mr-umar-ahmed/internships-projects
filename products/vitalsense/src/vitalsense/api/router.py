"""FastAPI router for VitalSense screening, DPDP consent/erasure, doctor overrides, and FHIR mock."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, desc, select
from sqlalchemy.orm import Session, sessionmaker

from platform_core.data_contracts import (
    VITALSENSE_DISCLAIMER,
    ClinicalAssessmentRequest,
    VitalReading,
)
from platform_core.explain import (
    CounterfactualChange,
    CounterfactualResult,
    FeatureAttribution,
    LocalExplanation,
)
from platform_core.privacy import scrub_pii_text
from platform_core.serving import AuthConfig, Role, TokenPayload, make_role_dependency
from platform_core.serving.db import AuditLogEntry, ConsentRecord, DoctorFeedbackRecord
from vitalsense.clinical import (
    build_abdm_mock_record,
    evaluate_triage,
    export_fhir_r4_bundle,
    generate_prevention_plan,
    import_fhir_r4_bundle,
    simulate_lifestyle_what_if,
)
from vitalsense.explain import ExplanationContext, explain_prediction


class ConsentUpdateRequest(BaseModel):
    """DPDP Act 2023 consent opt-in / update payload."""

    patient_id: str = Field(min_length=1, max_length=64)
    purpose: str = Field(default="risk_screening_demo", max_length=64)
    granted: bool


class DoctorOverrideRequest(BaseModel):
    """Human-in-the-loop clinician triage override payload."""

    patient_id: str = Field(min_length=1, max_length=64)
    model_risk: float = Field(ge=0.0, le=1.0)
    override_triage: str = Field(pattern="^(routine|see_doctor_soon|urgent)$")
    notes: str = Field(default="", max_length=1000)


class WhatIfSimulationRequest(BaseModel):
    """Educational lifestyle sensitivity simulation payload."""

    baseline_risk: float = Field(ge=0.001, le=0.999)
    delta_sbp_mmhg: float = Field(default=0.0, ge=-60.0, le=40.0)
    delta_glucose_mg_dl: float = Field(default=0.0, ge=-150.0, le=100.0)
    delta_bmi: float = Field(default=0.0, ge=-10.0, le=10.0)


class FHIRExportRequest(BaseModel):
    """Payload to export patient vitals and screening result as FHIR R4 Bundle."""

    patient_id: str
    sex: str = "unknown"
    age_years: int = Field(ge=0, le=120)
    vitals: VitalReading
    risk_probability: float = Field(ge=0.0, le=1.0)
    triage_level: str = "routine"


def _compute_screening_risk(
    req: ClinicalAssessmentRequest,
) -> tuple[float, float, list[FeatureAttribution]]:
    latest = req.vitals[-1] if req.vitals else None
    sbp = latest.systolic_bp_mmhg if latest and latest.systolic_bp_mmhg is not None else 120.0
    glu = latest.glucose_mg_dl if latest and latest.glucose_mg_dl is not None else 100.0
    bmi = req.bmi if req.bmi is not None else 25.0

    # Transparent calibrated screening score for interactive API/UI demo
    age_term = 0.03 * (req.age_years - 45.0)
    sbp_term = 0.025 * (sbp - 125.0)
    glu_term = 0.022 * (glu - 115.0)
    bmi_term = 0.08 * (bmi - 25.0)
    logit = -0.4 + age_term + sbp_term + glu_term + bmi_term
    prob = float(1.0 / (1.0 + math.exp(-logit)))
    uncertainty = round(0.04 + 0.12 * (1.0 - abs(2.0 * prob - 1.0)), 4)

    attributions = sorted(
        [
            FeatureAttribution(
                feature="glucose_mg_dl", value=round(glu, 1), attribution=round(glu_term * 0.25, 4)
            ),
            FeatureAttribution(
                feature="systolic_bp_mmhg",
                value=round(sbp, 1),
                attribution=round(sbp_term * 0.25, 4),
            ),
            FeatureAttribution(
                feature="bmi", value=round(bmi, 1), attribution=round(bmi_term * 0.25, 4)
            ),
            FeatureAttribution(
                feature="age_years",
                value=float(req.age_years),
                attribution=round(age_term * 0.25, 4),
            ),
        ],
        key=lambda a: abs(a.attribution),
        reverse=True,
    )
    return round(prob, 4), uncertainty, attributions


def build_vitalsense_router(
    *,
    auth_config: AuthConfig,
    session_factory: sessionmaker[Session],
) -> APIRouter:
    """Create RBAC-protected VitalSense API router backed by SQLAlchemy."""
    router = APIRouter(prefix="/api/v1/vitalsense", tags=["vitalsense"])
    any_clinical_role: Any = make_role_dependency(
        auth_config, Role.PATIENT, Role.DOCTOR, Role.ADMIN
    )
    doctor_or_admin: Any = make_role_dependency(auth_config, Role.DOCTOR, Role.ADMIN)

    @router.post("/consent")
    def upsert_consent(
        payload: ConsentUpdateRequest,
        claims: TokenPayload = Depends(any_clinical_role),  # noqa: B008
    ) -> dict[str, Any]:
        with session_factory() as db:
            rec = ConsentRecord(
                patient_id=payload.patient_id,
                purpose=payload.purpose,
                granted=payload.granted,
            )
            db.add(rec)
            db.add(
                AuditLogEntry(
                    actor_id=claims.sub,
                    actor_role=claims.role.value,
                    product="vitalsense",
                    action="consent_update",
                    resource_id=payload.patient_id,
                    details=f"purpose={payload.purpose};granted={payload.granted}",
                )
            )
            db.commit()
        return {
            "status": "recorded",
            "patient_id": payload.patient_id,
            "granted": payload.granted,
            "disclaimer": VITALSENSE_DISCLAIMER,
        }

    @router.delete("/consent/{patient_id}")
    def erase_patient_data(
        patient_id: str,
        claims: TokenPayload = Depends(any_clinical_role),  # noqa: B008
    ) -> dict[str, Any]:
        """DPDP Act 2023 right-to-erasure endpoint removing consent & feedback rows."""
        with session_factory() as db:
            del_consent = db.execute(
                delete(ConsentRecord).where(ConsentRecord.patient_id == patient_id)
            )
            del_fb = db.execute(
                delete(DoctorFeedbackRecord).where(DoctorFeedbackRecord.patient_id == patient_id)
            )
            db.add(
                AuditLogEntry(
                    actor_id=claims.sub,
                    actor_role=claims.role.value,
                    product="vitalsense",
                    action="dpdp_data_erasure",
                    resource_id=patient_id,
                    details="Patient consent and feedback records erased.",
                )
            )
            db.commit()
        return {
            "status": "erased",
            "patient_id": patient_id,
            "deleted_consent_rows": int(del_consent.rowcount or 0),  # type: ignore[attr-defined]
            "deleted_feedback_rows": int(del_fb.rowcount or 0),  # type: ignore[attr-defined]
        }

    @router.post("/assess")
    def assess_patient(
        req: ClinicalAssessmentRequest,
        claims: TokenPayload = Depends(any_clinical_role),  # noqa: B008
    ) -> dict[str, Any]:
        with session_factory() as db:
            latest_consent = db.scalars(
                select(ConsentRecord)
                .where(ConsentRecord.patient_id == req.patient_id)
                .order_by(desc(ConsentRecord.id))
                .limit(1)
            ).first()
            if latest_consent is not None and not latest_consent.granted:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Consent has been withdrawn for this patient_id.",
                )

            risk_prob, std_val, attrs = _compute_screening_risk(req)
            latest_vitals = req.vitals[-1] if req.vitals else None
            missing_core_vitals = latest_vitals is None or (
                latest_vitals.systolic_bp_mmhg is None
                and latest_vitals.glucose_mg_dl is None
                and latest_vitals.spo2_pct is None
                and latest_vitals.heart_rate_bpm is None
            )
            defer = missing_core_vitals or std_val > 0.13 or (0.40 <= risk_prob <= 0.60)

            triage = evaluate_triage(
                latest_vitals=latest_vitals,
                risk_probability=risk_prob,
                defer_to_clinician=defer,
                history=req.vitals,
            )
            plan = generate_prevention_plan(
                systolic_bp=latest_vitals.systolic_bp_mmhg if latest_vitals else None,
                glucose_mg_dl=latest_vitals.glucose_mg_dl if latest_vitals else None,
                bmi=req.bmi,
                risk_probability=risk_prob,
            )

            cf_changes: list[CounterfactualChange] = []
            if (
                latest_vitals
                and latest_vitals.glucose_mg_dl
                and latest_vitals.glucose_mg_dl > 130.0
            ):
                cf_changes.append(
                    CounterfactualChange(
                        feature="glucose_mg_dl",
                        original_value=float(latest_vitals.glucose_mg_dl),
                        counterfactual_value=120.0,
                        delta=round(120.0 - float(latest_vitals.glucose_mg_dl), 1),
                    )
                )

            ctx = ExplanationContext(
                task_name="cardiometabolic_screening",
                calibrated_probability=risk_prob,
                uncertainty_std=std_val,
                defer_to_clinician=defer,
                local_explanation=LocalExplanation(
                    method="shap_linear_screening",
                    base_value=0.35,
                    predicted_value=risk_prob,
                    attributions=attrs,
                ),
                counterfactuals=(
                    [
                        CounterfactualResult(
                            original_probability=risk_prob,
                            counterfactual_probability=round(max(0.05, risk_prob - 0.18), 4),
                            risk_reduction=round(min(risk_prob - 0.05, 0.18), 4),
                            changes=cf_changes,
                            immutable_respected=True,
                            method="actionable_what_if",
                        )
                    ]
                    if cf_changes
                    else []
                ),
            )
            patient_exp, clinician_exp = explain_prediction(ctx, use_ollama=False)

            db.add(
                AuditLogEntry(
                    actor_id=claims.sub,
                    actor_role=claims.role.value,
                    product="vitalsense",
                    action="assess",
                    resource_id=req.patient_id,
                    details=f"triage={triage.level};risk={risk_prob};defer={defer}",
                )
            )
            db.commit()

        return {
            "patient_id": req.patient_id,
            "assessed_at_utc": datetime.now(UTC).isoformat(),
            "risk_probability": risk_prob,
            "uncertainty_std": std_val,
            "defer_to_clinician": defer,
            "triage": triage.model_dump(),
            "prevention_plan": plan.model_dump(),
            "patient_explanation": patient_exp.model_dump(),
            "clinician_explanation": clinician_exp.model_dump(),
            "disclaimer": VITALSENSE_DISCLAIMER,
        }

    @router.post("/what-if")
    def lifestyle_what_if(
        payload: WhatIfSimulationRequest,
        _: TokenPayload = Depends(any_clinical_role),  # noqa: B008
    ) -> dict[str, Any]:
        return simulate_lifestyle_what_if(
            baseline_risk=payload.baseline_risk,
            delta_sbp_mmhg=payload.delta_sbp_mmhg,
            delta_glucose_mg_dl=payload.delta_glucose_mg_dl,
            delta_bmi=payload.delta_bmi,
        ).model_dump()

    @router.post("/doctor/override")
    def submit_doctor_override(
        payload: DoctorOverrideRequest,
        claims: TokenPayload = Depends(doctor_or_admin),  # noqa: B008
    ) -> dict[str, Any]:
        safe_notes = scrub_pii_text(payload.notes)
        with session_factory() as db:
            fb = DoctorFeedbackRecord(
                patient_id=payload.patient_id,
                doctor_id=claims.sub,
                model_risk=payload.model_risk,
                override_triage=payload.override_triage,
                notes=safe_notes,
            )
            db.add(fb)
            db.add(
                AuditLogEntry(
                    actor_id=claims.sub,
                    actor_role=claims.role.value,
                    product="vitalsense",
                    action="doctor_override",
                    resource_id=payload.patient_id,
                    details=f"override_triage={payload.override_triage}",
                )
            )
            db.commit()
            db.refresh(fb)
        return {
            "id": fb.id,
            "patient_id": fb.patient_id,
            "override_triage": fb.override_triage,
            "notes": fb.notes,
        }

    @router.get("/doctor/patients")
    def list_doctor_dashboard(
        _: TokenPayload = Depends(doctor_or_admin),  # noqa: B008
    ) -> dict[str, Any]:
        with session_factory() as db:
            feedbacks = db.scalars(
                select(DoctorFeedbackRecord).order_by(desc(DoctorFeedbackRecord.id)).limit(25)
            ).all()
            audits = db.scalars(
                select(AuditLogEntry)
                .where(AuditLogEntry.product == "vitalsense")
                .order_by(desc(AuditLogEntry.id))
                .limit(25)
            ).all()
        return {
            "feedbacks": [
                {
                    "id": f.id,
                    "patient_id": f.patient_id,
                    "doctor_id": f.doctor_id,
                    "model_risk": f.model_risk,
                    "override_triage": f.override_triage,
                    "notes": f.notes,
                    "created_at": f.created_at.isoformat(),
                }
                for f in feedbacks
            ],
            "audit_logs": [
                {
                    "id": a.id,
                    "actor_id": a.actor_id,
                    "actor_role": a.actor_role,
                    "action": a.action,
                    "resource_id": a.resource_id,
                    "details": a.details,
                    "created_at": a.created_at.isoformat(),
                }
                for a in audits
            ],
            "disclaimer": VITALSENSE_DISCLAIMER,
        }

    @router.post("/fhir/export")
    def fhir_export(
        payload: FHIRExportRequest,
        _: TokenPayload = Depends(any_clinical_role),  # noqa: B008
    ) -> dict[str, Any]:
        return export_fhir_r4_bundle(
            patient_id=payload.patient_id,
            sex=payload.sex,
            age_years=payload.age_years,
            vitals=payload.vitals,
            risk_probability=payload.risk_probability,
            triage_level=payload.triage_level,
        )

    @router.post("/fhir/import")
    def fhir_import(
        bundle: dict[str, Any],
        _: TokenPayload = Depends(any_clinical_role),  # noqa: B008
    ) -> dict[str, Any]:
        try:
            reading = import_fhir_r4_bundle(bundle)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return reading.model_dump(mode="json")

    @router.post("/abdm/mock")
    def abdm_mock_envelope(
        patient_id: str,
        abha_number_mock: str,
        _: TokenPayload = Depends(any_clinical_role),  # noqa: B008
    ) -> dict[str, Any]:
        try:
            rec = build_abdm_mock_record(patient_id=patient_id, abha_number_mock=abha_number_mock)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return rec.model_dump()

    return router
