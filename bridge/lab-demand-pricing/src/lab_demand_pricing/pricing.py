"""Diagnostic lab slot, bundle, and reagent-expiry pricing engine (patient-agnostic)."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd
from pydantic import BaseModel

from platform_core.data_contracts import (
    LAB_SLOT_PRICING_SCHEMA,
    PROHIBITED_CLINICAL_PRICING_FIELDS,
    LabSlotPricingRequest,
    reject_prohibited_columns,
    validate_dataframe,
)


class LabSlotQuote(BaseModel):
    """Patient-agnostic INR quote for a diagnostic lab collection slot."""

    slot_id: str
    test_package_code: str
    base_price_inr: float
    quoted_price_inr: float
    mrp_cap_inr: float
    off_peak_discount_pct: float
    bundle_discount_pct: float
    reagent_expiry_discount_pct: float
    total_discount_pct: float
    load_balance_action: str
    ethics_policy: str = "Strictly independent of patient health condition or urgency."


class SlotAllocationPlan(BaseModel):
    """Daily lab capacity load-balancing summary across morning/midday/evening slots."""

    slot_quotes: list[LabSlotQuote]
    projected_utilization_variance_before: float
    projected_utilization_variance_after: float
    mean_quoted_price_inr: float


def generate_synthetic_lab_slots(
    *,
    num_days: int = 5,
    seed: int = 42,
) -> pd.DataFrame:
    """Generate synthetic Indian diagnostic lab slot inventory and reagent-expiry rows."""
    rng = np.random.default_rng(seed)
    packages = [
        ("CBC_BASIC", 450.0, 600.0),
        ("LIPID_PANEL", 850.0, 1200.0),
        ("HBA1C_THYROID_BUNDLE", 1400.0, 1950.0),
        ("COMPREHENSIVE_METABOLIC", 2200.0, 2900.0),
    ]
    rows: list[dict[str, object]] = []
    for day in range(num_days):
        for hour in (7, 9, 12, 14, 17, 19):
            pkg_code, base_p, mrp_p = packages[(day + hour) % len(packages)]
            # Realistic morning rush (07-10) vs quiet afternoon (12-15)
            util_mean = 0.85 if hour <= 10 else (0.28 if hour <= 15 else 0.55)
            util = float(np.clip(rng.normal(util_mean, 0.12), 0.05, 0.98))
            rows.append(
                {
                    "slot_id": f"day{day}_hr{hour}_{pkg_code}",
                    "test_package_code": pkg_code,
                    "hour_of_day": int(hour),
                    "slot_utilization_ratio": round(util, 3),
                    "is_bundle": 1 if "BUNDLE" in pkg_code or "COMPREHENSIVE" in pkg_code else 0,
                    "reagent_days_to_expiry": int(rng.integers(3, 45)),
                    "base_price_inr": base_p,
                    "mrp_cap_inr": mrp_p,
                }
            )
    df = pd.DataFrame(rows)
    reject_prohibited_columns(df.columns, PROHIBITED_CLINICAL_PRICING_FIELDS, "synthetic_lab_slots")
    validate_dataframe(df, LAB_SLOT_PRICING_SCHEMA, "synthetic_lab_slots")
    return df


class LabDemandPricingEngine:
    """Optimizes lab slot utilization & reagent waste with zero clinical attributes."""

    def __init__(self, *, min_price_ratio_of_base: float = 0.65) -> None:
        self.min_price_ratio_of_base = min_price_ratio_of_base

    def quote_slot(self, req: LabSlotPricingRequest) -> LabSlotQuote:
        """Compute bounded off-peak, bundle, and reagent-expiry discounts."""
        hour = req.slot_start_utc.hour
        util = req.slot_utilization_ratio

        # TODO(umar): Tune capacity-smoothing discount weights & bundle synergy curves
        # for regional lab throughput targets (using strictly non-clinical signals).
        # Set USE_REFERENCE_LAB_PRICING=0 when evaluating custom elasticity schedules.
        if os.getenv("USE_REFERENCE_LAB_PRICING", "1") == "1":
            off_peak_disc = (
                0.15 if (11 <= hour <= 16 and util < 0.45) else (0.08 if util < 0.30 else 0.0)
            )
            bundle_disc = min(0.12, 0.04 * (req.bundle_size - 1)) if req.is_bundle else 0.0
            expiry_disc = (
                0.10
                if req.reagent_days_to_expiry is not None and req.reagent_days_to_expiry <= 10
                else 0.0
            )
        else:
            off_peak_disc = 0.08 if util < 0.40 else 0.0
            bundle_disc = 0.05 if req.is_bundle else 0.0
            expiry_disc = (
                0.05
                if req.reagent_days_to_expiry is not None and req.reagent_days_to_expiry <= 7
                else 0.0
            )

        raw_disc = off_peak_disc + bundle_disc + expiry_disc
        max_allowed_disc = 1.0 - self.min_price_ratio_of_base
        eff_disc = min(raw_disc, max_allowed_disc)
        raw_quote = req.base_price_inr * (1.0 - eff_disc)
        quoted = float(
            np.clip(raw_quote, req.base_price_inr * self.min_price_ratio_of_base, req.mrp_cap_inr)
        )

        if util >= 0.80:
            action = "peak_anchor_shift_traffic"
        elif eff_disc >= 0.12:
            action = "strong_offpeak_reagent_incentive"
        elif eff_disc > 0.0:
            action = "moderate_slot_discount"
        else:
            action = "standard_catalog_rate"

        return LabSlotQuote(
            slot_id=req.slot_id,
            test_package_code=req.test_package_code,
            base_price_inr=round(req.base_price_inr, 2),
            quoted_price_inr=round(quoted, 2),
            mrp_cap_inr=round(req.mrp_cap_inr, 2),
            off_peak_discount_pct=round(off_peak_disc * 100.0, 2),
            bundle_discount_pct=round(bundle_disc * 100.0, 2),
            reagent_expiry_discount_pct=round(expiry_disc * 100.0, 2),
            total_discount_pct=round((1.0 - quoted / req.base_price_inr) * 100.0, 2),
            load_balance_action=action,
        )

    def simulate_load_balancing(self, slots_df: pd.DataFrame) -> SlotAllocationPlan:
        """Price a batch of synthetic lab slots and estimate off-peak shift variance."""
        reject_prohibited_columns(slots_df.columns, PROHIBITED_CLINICAL_PRICING_FIELDS, "lab_batch")
        quotes: list[LabSlotQuote] = []
        utils_before: list[float] = []
        utils_after: list[float] = []
        base_day = datetime(2026, 6, 1, tzinfo=UTC)

        for _, row in slots_df.iterrows():
            req = LabSlotPricingRequest(
                slot_id=str(row["slot_id"]),
                test_package_code=str(row["test_package_code"]),
                slot_start_utc=base_day + timedelta(hours=int(row["hour_of_day"])),
                slot_utilization_ratio=float(row["slot_utilization_ratio"]),
                is_bundle=bool(int(row["is_bundle"])),
                bundle_size=3 if int(row["is_bundle"]) == 1 else 1,
                reagent_days_to_expiry=(
                    int(row["reagent_days_to_expiry"])
                    if pd.notna(row["reagent_days_to_expiry"])
                    else None
                ),
                base_price_inr=float(row["base_price_inr"]),
                mrp_cap_inr=float(row["mrp_cap_inr"]),
            )
            quote = self.quote_slot(req)
            quotes.append(quote)
            u = req.slot_utilization_ratio
            utils_before.append(u)
            # Off-peak discounts attract bookings (~0.18 lift per 15% discount), smoothing load
            shifted = float(
                np.clip(
                    u + 0.012 * quote.off_peak_discount_pct - (0.06 if u > 0.8 else 0.0), 0.05, 0.95
                )
            )
            utils_after.append(shifted)

        return SlotAllocationPlan(
            slot_quotes=quotes,
            projected_utilization_variance_before=round(float(np.var(utils_before)), 5),
            projected_utilization_variance_after=round(float(np.var(utils_after)), 5),
            mean_quoted_price_inr=round(float(np.mean([q.quoted_price_inr for q in quotes])), 2),
        )
