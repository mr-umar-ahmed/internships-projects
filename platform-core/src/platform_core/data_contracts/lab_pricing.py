"""Data contracts for Bridge: Diagnostic Lab Demand Pricing (strict non-clinical pricing rule)."""

from __future__ import annotations

from datetime import datetime

import pandera.pandas as pa
from pydantic import BaseModel, ConfigDict, Field, model_validator

PROHIBITED_CLINICAL_PRICING_FIELDS: set[str] = {
    "patient_id",
    "diagnosis",
    "disease",
    "risk_score",
    "urgency",
    "clinical_urgency",
    "patient_condition",
    "triage_level",
    "symptoms",
    "glucose_mg_dl",
    "systolic_bp_mmhg",
}


class LabSlotPricingRequest(BaseModel):
    """Slot/bundle/expiry pricing request with strict exclusion of patient health state."""

    model_config = ConfigDict(extra="forbid")

    slot_id: str = Field(min_length=1, max_length=64)
    test_package_code: str = Field(min_length=1, max_length=64)
    slot_start_utc: datetime
    slot_utilization_ratio: float = Field(ge=0.0, le=1.0)
    is_bundle: bool = False
    bundle_size: int = Field(default=1, ge=1, le=20)
    reagent_days_to_expiry: int | None = Field(default=None, ge=0)
    base_price_inr: float = Field(gt=0.0)
    mrp_cap_inr: float = Field(gt=0.0)

    @model_validator(mode="after")
    def _validate_cap(self) -> LabSlotPricingRequest:
        if self.base_price_inr > self.mrp_cap_inr:
            raise ValueError("base_price_inr cannot exceed mrp_cap_inr")
        return self


LAB_SLOT_PRICING_SCHEMA = pa.DataFrameSchema(
    columns={
        "slot_id": pa.Column(str),
        "test_package_code": pa.Column(str),
        "hour_of_day": pa.Column(int, checks=pa.Check.in_range(0, 23), coerce=True),
        "slot_utilization_ratio": pa.Column(float, checks=pa.Check.in_range(0.0, 1.0), coerce=True),
        "is_bundle": pa.Column(int, checks=pa.Check.isin([0, 1]), coerce=True),
        "reagent_days_to_expiry": pa.Column(int, checks=pa.Check.ge(0), nullable=True, coerce=True),
        "base_price_inr": pa.Column(float, checks=pa.Check.gt(0), coerce=True),
        "mrp_cap_inr": pa.Column(float, checks=pa.Check.gt(0), coerce=True),
    },
    strict=True,
)
