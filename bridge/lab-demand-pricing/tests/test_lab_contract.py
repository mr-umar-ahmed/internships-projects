"""Contract and ethics policy tests for bridge/lab-demand-pricing."""

from __future__ import annotations

import pandas as pd
import pytest

from lab_demand_pricing import HARD_ETHICS_POLICY
from platform_core.data_contracts import (
    LAB_SLOT_PRICING_SCHEMA,
    PROHIBITED_CLINICAL_PRICING_FIELDS,
    ContractValidationError,
    reject_prohibited_columns,
    validate_dataframe,
)


def test_hard_ethics_policy_and_schema() -> None:
    assert "strictly prohibited" in HARD_ETHICS_POLICY
    df = pd.DataFrame(
        [
            {
                "slot_id": "slot-14",
                "test_package_code": "LIPID_PANEL",
                "hour_of_day": 14,
                "slot_utilization_ratio": 0.2,
                "is_bundle": 1,
                "reagent_days_to_expiry": 7,
                "base_price_inr": 700.0,
                "mrp_cap_inr": 1000.0,
            }
        ]
    )
    reject_prohibited_columns(df.columns, PROHIBITED_CLINICAL_PRICING_FIELDS, "lab_slot")
    assert validate_dataframe(df, LAB_SLOT_PRICING_SCHEMA, "lab_slot").valid

    bad = df.assign(risk_score=0.91)
    with pytest.raises(ContractValidationError):
        reject_prohibited_columns(bad.columns, PROHIBITED_CLINICAL_PRICING_FIELDS, "lab_slot")
