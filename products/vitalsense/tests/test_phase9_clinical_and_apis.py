"""Tests for Phase 9 VitalSense clinical modules, Alembic/DB, and FastAPI endpoints."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from platform_core.data_contracts import VitalReading
from platform_core.serving import AuthConfig, Role, create_access_token
from platform_core.serving.gateway import create_platform_gateway
from vitalsense.clinical import (
    build_abdm_mock_record,
    evaluate_triage,
    export_fhir_r4_bundle,
    generate_prevention_plan,
    import_fhir_r4_bundle,
    simulate_lifestyle_what_if,
)
from vitalsense.data.audit import find_repo_root


def test_alembic_upgrade_head_on_sqlite(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = find_repo_root()
    db_path = tmp_path / "alembic_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    cfg = Config(str(root / "infra" / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "infra" / "alembic"))
    command.upgrade(cfg, "head")
    assert db_path.exists()


def test_clinical_triage_trends_prevention_and_fhir_roundtrip() -> None:
    now = datetime.now(UTC)
    history = [
        VitalReading(
            patient_id="p1",
            recorded_at=now - timedelta(days=60),
            systolic_bp_mmhg=120.0,
            diastolic_bp_mmhg=78.0,
            glucose_mg_dl=105.0,
        ),
        VitalReading(
            patient_id="p1",
            recorded_at=now - timedelta(days=30),
            systolic_bp_mmhg=134.0,
            diastolic_bp_mmhg=84.0,
            glucose_mg_dl=125.0,
        ),
        VitalReading(
            patient_id="p1",
            recorded_at=now,
            systolic_bp_mmhg=146.0,
            diastolic_bp_mmhg=92.0,
            glucose_mg_dl=148.0,
        ),
    ]
    triage = evaluate_triage(
        latest_vitals=history[-1],
        risk_probability=0.58,
        defer_to_clinician=False,
        history=history,
    )
    assert triage.level == "see_doctor_soon"
    assert len(triage.trend_alerts) >= 2

    urgent = evaluate_triage(
        latest_vitals=VitalReading(
            patient_id="p2",
            recorded_at=now,
            systolic_bp_mmhg=190.0,
            diastolic_bp_mmhg=122.0,
            spo2_pct=88.0,
        ),
        risk_probability=0.82,
        defer_to_clinician=True,
    )
    assert urgent.level == "urgent"

    plan = generate_prevention_plan(
        systolic_bp=146.0,
        glucose_mg_dl=160.0,
        bmi=28.0,
        risk_probability=0.65,
    )
    citations = " ".join(a.guideline_citation for a in plan.actions)
    assert "WHO" in citations and "ICMR" in citations and "ADA" in citations

    what_if = simulate_lifestyle_what_if(
        baseline_risk=0.70, delta_sbp_mmhg=-15.0, delta_glucose_mg_dl=-35.0, delta_bmi=-2.0
    )
    assert what_if.simulated_risk < what_if.baseline_risk
    assert what_if.educational_only is True

    bundle = export_fhir_r4_bundle(
        patient_id="p1",
        sex="female",
        age_years=48,
        vitals=history[-1],
        risk_probability=0.58,
        triage_level=triage.level,
    )
    parsed = import_fhir_r4_bundle(bundle)
    assert parsed.patient_id == "p1"
    assert parsed.systolic_bp_mmhg == 146.0

    abdm = build_abdm_mock_record(patient_id="p1", abha_number_mock="12-3456-7890-1234")
    assert "MOCK_ONLY" in abdm.integration_mode


def test_vitalsense_gateway_rbac_consent_dpdp_and_doctor_override(tmp_path: Path) -> None:
    secret = "phase9-unit-test-jwt-secret-key-2026"  # noqa: S105
    app = create_platform_gateway(
        database_url=f"sqlite:///{(tmp_path / 'gw.db').as_posix()}",
        auth_config=AuthConfig(secret_key=secret),
    )
    client = TestClient(app)

    pat_tok = create_access_token(subject="pat-10", role=Role.PATIENT, secret_key=secret)
    doc_tok = create_access_token(subject="doc-10", role=Role.DOCTOR, secret_key=secret)
    adm_tok = create_access_token(subject="adm-10", role=Role.ADMIN, secret_key=secret)

    # Grant consent
    c_resp = client.post(
        "/api/v1/vitalsense/consent",
        json={"patient_id": "pat-10", "purpose": "risk_screening_demo", "granted": True},
        headers={"Authorization": f"Bearer {pat_tok}"},
    )
    assert c_resp.status_code == 200

    # Assess patient
    a_resp = client.post(
        "/api/v1/vitalsense/assess",
        json={
            "patient_id": "pat-10",
            "age_years": 54,
            "sex": "male",
            "bmi": 29.5,
            "consent_granted": True,
            "vitals": [
                {
                    "patient_id": "pat-10",
                    "recorded_at": datetime.now(UTC).isoformat(),
                    "systolic_bp_mmhg": 148.0,
                    "diastolic_bp_mmhg": 92.0,
                    "glucose_mg_dl": 175.0,
                }
            ],
        },
        headers={"Authorization": f"Bearer {pat_tok}"},
    )
    assert a_resp.status_code == 200
    assert "NOT A MEDICAL DEVICE" in a_resp.json()["disclaimer"]

    # Doctor override (patient must get 403, doctor gets 200)
    assert (
        client.post(
            "/api/v1/vitalsense/doctor/override",
            json={
                "patient_id": "pat-10",
                "model_risk": 0.65,
                "override_triage": "urgent",
                "notes": "Call 9876543210",
            },
            headers={"Authorization": f"Bearer {pat_tok}"},
        ).status_code
        == 403
    )
    ov_resp = client.post(
        "/api/v1/vitalsense/doctor/override",
        json={
            "patient_id": "pat-10",
            "model_risk": 0.65,
            "override_triage": "urgent",
            "notes": "Call 9876543210",
        },
        headers={"Authorization": f"Bearer {doc_tok}"},
    )
    assert ov_resp.status_code == 200
    assert "9876543210" not in ov_resp.json()["notes"]

    # Doctor list & MLOps rollback
    assert (
        client.get(
            "/api/v1/vitalsense/doctor/patients", headers={"Authorization": f"Bearer {doc_tok}"}
        ).status_code
        == 200
    )
    assert (
        client.get(
            "/api/v1/mlops/models", headers={"Authorization": f"Bearer {adm_tok}"}
        ).status_code
        == 200
    )
    rb = client.post(
        "/api/v1/mlops/rollback",
        json={"model_name": "vitalsense_multitask", "target_version": "1"},
        headers={"Authorization": f"Bearer {adm_tok}"},
    )
    assert rb.status_code == 200
    assert rb.json()["model"]["champion_version"] == "1"

    # DPDP Right to Erasure
    del_resp = client.delete(
        "/api/v1/vitalsense/consent/pat-10",
        headers={"Authorization": f"Bearer {pat_tok}"},
    )
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted_consent_rows"] >= 1
