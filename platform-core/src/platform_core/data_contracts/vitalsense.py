"""Pydantic DTOs and Pandera schemas for VitalSense (public/synthetic healthcare data only)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

import pandera.pandas as pa
from pydantic import BaseModel, ConfigDict, Field, model_validator

VITALSENSE_DISCLAIMER = (
    "NOT A MEDICAL DEVICE. For educational and research demonstration only; "
    "do not use for clinical diagnosis or treatment."
)


class VitalReading(BaseModel):
    """Single timestamped vital-signs reading with physiological sanity bounds."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    patient_id: str = Field(min_length=1, max_length=64)
    recorded_at: datetime
    systolic_bp_mmhg: float | None = Field(default=None, ge=50.0, le=280.0)
    diastolic_bp_mmhg: float | None = Field(default=None, ge=30.0, le=180.0)
    heart_rate_bpm: float | None = Field(default=None, ge=25.0, le=240.0)
    spo2_pct: float | None = Field(default=None, ge=50.0, le=100.0)
    glucose_mg_dl: float | None = Field(default=None, ge=20.0, le=800.0)
    sleep_hours: float | None = Field(default=None, ge=0.0, le=24.0)
    steps_count: int | None = Field(default=None, ge=0, le=100_000)

    @model_validator(mode="after")
    def _validate_bp_ordering(self) -> VitalReading:
        if (
            self.systolic_bp_mmhg is not None
            and self.diastolic_bp_mmhg is not None
            and self.systolic_bp_mmhg <= self.diastolic_bp_mmhg
        ):
            raise ValueError("systolic_bp_mmhg must be strictly greater than diastolic_bp_mmhg")
        return self


class ClinicalAssessmentRequest(BaseModel):
    """Consent-gated clinical assessment input contract for VitalSense APIs."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    patient_id: str = Field(min_length=1, max_length=64)
    age_years: int = Field(ge=0, le=120)
    sex: Literal["female", "male", "other", "unknown"]
    bmi: float | None = Field(default=None, ge=10.0, le=80.0)
    consent_granted: bool
    consent_purpose: Literal["risk_screening_demo", "research_eval"] = "risk_screening_demo"
    vitals: list[VitalReading] = Field(default_factory=list)
    disclaimer_acknowledged: bool = True

    @model_validator(mode="after")
    def _require_consent(self) -> ClinicalAssessmentRequest:
        if not self.consent_granted:
            raise ValueError("Explicit patient consent (consent_granted=True) is required.")
        return self


PIMA_DIABETES_SCHEMA = pa.DataFrameSchema(
    columns={
        "Pregnancies": pa.Column(int, checks=pa.Check.in_range(0, 25), nullable=False),
        "Glucose": pa.Column(float, checks=pa.Check.in_range(0, 400), coerce=True),
        "BloodPressure": pa.Column(float, checks=pa.Check.in_range(0, 220), coerce=True),
        "SkinThickness": pa.Column(float, checks=pa.Check.in_range(0, 120), coerce=True),
        "Insulin": pa.Column(float, checks=pa.Check.in_range(0, 1000), coerce=True),
        "BMI": pa.Column(float, checks=pa.Check.in_range(0, 80), coerce=True),
        "DiabetesPedigreeFunction": pa.Column(float, checks=pa.Check.in_range(0, 5), coerce=True),
        "Age": pa.Column(int, checks=pa.Check.in_range(1, 120), coerce=True),
        "Outcome": pa.Column(int, checks=pa.Check.isin([0, 1]), coerce=True),
    },
    strict=True,
)


HEART_DISEASE_SCHEMA = pa.DataFrameSchema(
    columns={
        "age": pa.Column(float, checks=pa.Check.in_range(1, 120), coerce=True),
        "sex": pa.Column(int, checks=pa.Check.isin([0, 1]), coerce=True),
        "chest_pain_type": pa.Column(int, checks=pa.Check.in_range(0, 4), coerce=True),
        "resting_bp": pa.Column(float, checks=pa.Check.in_range(50, 260), coerce=True),
        "serum_cholesterol": pa.Column(float, checks=pa.Check.in_range(0, 700), coerce=True),
        "fasting_blood_sugar": pa.Column(int, checks=pa.Check.isin([0, 1]), coerce=True),
        "resting_ecg": pa.Column(int, checks=pa.Check.in_range(0, 2), coerce=True),
        "max_heart_rate": pa.Column(float, checks=pa.Check.in_range(40, 250), coerce=True),
        "exercise_induced_angina": pa.Column(int, checks=pa.Check.isin([0, 1]), coerce=True),
        "oldpeak": pa.Column(float, checks=pa.Check.in_range(-2.0, 10.0), coerce=True),
        "st_slope": pa.Column(int, checks=pa.Check.in_range(0, 3), coerce=True),
        "major_vessels": pa.Column(
            float, checks=pa.Check.in_range(0, 4), nullable=True, coerce=True
        ),
        "thal": pa.Column(float, checks=pa.Check.in_range(0, 7), nullable=True, coerce=True),
        "target": pa.Column(int, checks=pa.Check.isin([0, 1]), coerce=True),
    },
    strict=True,
)


CKD_SCHEMA = pa.DataFrameSchema(
    columns={
        "age": pa.Column(float, checks=pa.Check.in_range(0, 120), nullable=True, coerce=True),
        "bp": pa.Column(float, checks=pa.Check.in_range(40, 250), nullable=True, coerce=True),
        "bgr": pa.Column(float, checks=pa.Check.in_range(20, 600), nullable=True, coerce=True),
        "bu": pa.Column(float, checks=pa.Check.in_range(1, 500), nullable=True, coerce=True),
        "sc": pa.Column(float, checks=pa.Check.in_range(0.1, 100), nullable=True, coerce=True),
        "hemo": pa.Column(float, checks=pa.Check.in_range(2.0, 25.0), nullable=True, coerce=True),
        "htn": pa.Column("Int64", checks=pa.Check.isin([0, 1]), nullable=True, coerce=True),
        "dm": pa.Column("Int64", checks=pa.Check.isin([0, 1]), nullable=True, coerce=True),
        "target": pa.Column(int, checks=pa.Check.isin([0, 1]), coerce=True),
    },
    strict=False,
)


STROKE_SCHEMA = pa.DataFrameSchema(
    columns={
        "gender": pa.Column(str, checks=pa.Check.isin(["Male", "Female", "Other"])),
        "age": pa.Column(float, checks=pa.Check.in_range(0, 120), coerce=True),
        "hypertension": pa.Column(int, checks=pa.Check.isin([0, 1]), coerce=True),
        "heart_disease": pa.Column(int, checks=pa.Check.isin([0, 1]), coerce=True),
        "avg_glucose_level": pa.Column(float, checks=pa.Check.in_range(20, 500), coerce=True),
        "bmi": pa.Column(float, checks=pa.Check.in_range(10, 100), nullable=True, coerce=True),
        "smoking_status": pa.Column(str),
        "stroke": pa.Column(int, checks=pa.Check.isin([0, 1]), coerce=True),
    },
    strict=False,
)


VITALS_TIMESERIES_SCHEMA = pa.DataFrameSchema(
    columns={
        "patient_id": pa.Column(str),
        "step_idx": pa.Column(int, checks=pa.Check.ge(0), coerce=True),
        "systolic_bp_mmhg": pa.Column(
            float, checks=pa.Check.in_range(50, 280), nullable=True, required=False, coerce=True
        ),
        "diastolic_bp_mmhg": pa.Column(
            float, checks=pa.Check.in_range(30, 180), nullable=True, required=False, coerce=True
        ),
        "heart_rate_bpm": pa.Column(
            float, checks=pa.Check.in_range(25, 240), nullable=True, required=False, coerce=True
        ),
        "spo2_pct": pa.Column(
            float, checks=pa.Check.in_range(50, 100), nullable=True, required=False, coerce=True
        ),
        "glucose_mg_dl": pa.Column(
            float, checks=pa.Check.in_range(20, 800), nullable=True, required=False, coerce=True
        ),
        "sleep_hours": pa.Column(
            float, checks=pa.Check.in_range(0, 24), nullable=True, required=False, coerce=True
        ),
        "steps_count": pa.Column(
            float, checks=pa.Check.in_range(0, 100_000), nullable=True, required=False, coerce=True
        ),
    },
    strict=False,
)
