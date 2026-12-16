"""Phase 10 tests: PriceMind Fairlearn proxy parity and red-team price safety."""

from __future__ import annotations

from datetime import UTC, datetime

import numpy as np
import pandas as pd
import pytest

from platform_core.data_contracts import (
    PROHIBITED_PRICING_ATTRIBUTES,
    PricingContextEvent,
    reject_prohibited_columns,
)
from pricemind.business import PriceGuardrailEngine
from pricemind.fairness import audit_pricemind_fairlearn_parity, detect_competitor_price_anomaly


def test_pricemind_fairlearn_parity_passes_on_non_discriminatory_quotes() -> None:
    rng = np.random.default_rng(7)
    n = 120
    df = pd.DataFrame(
        {
            "sku_id": [f"sku_{i}" for i in range(n)],
            "quoted_price": rng.normal(500.0, 8.0, size=n),
            "pincode_tier": rng.choice(["tier_1", "tier_2", "tier_3"], size=n),
        }
    )
    report = audit_pricemind_fairlearn_parity(
        df,
        feature_columns=["price_to_comp_ratio", "inventory_on_hand"],
        price_col="quoted_price",
        proxy_col="pincode_tier",
        max_dp_diff=0.25,
    )
    assert report.proxy_col == "pincode_tier"
    assert report.passes_fairlearn_parity is True

    # Deliberately introduce proxy discrimination and confirm Fairlearn catches it
    df_skewed = df.copy()
    df_skewed.loc[df_skewed["pincode_tier"] == "tier_1", "quoted_price"] = 620.0
    df_skewed.loc[df_skewed["pincode_tier"] != "tier_1", "quoted_price"] = 450.0
    skew_report = audit_pricemind_fairlearn_parity(
        df_skewed,
        feature_columns=["price_to_comp_ratio"],
        price_col="quoted_price",
        proxy_col="pincode_tier",
        max_dp_diff=0.10,
    )
    assert skew_report.demographic_parity_diff > 0.5
    assert skew_report.passes_fairlearn_parity is False

    # Red-team attempt to feed prohibited `pincode` or `gender` attribute
    with pytest.raises(ValueError):
        reject_prohibited_columns(
            ["price_to_comp_ratio", "pincode"],
            PROHIBITED_PRICING_ATTRIBUTES,
            "redteam_features",
        )


def test_pricemind_redteam_competitor_poison_and_mrp_bypass() -> None:
    anom = detect_competitor_price_anomaly(
        candidate_price=99999.0,
        historical_prices=[490.0, 500.0, 505.0, 498.0, 502.0],
        mrp_cap=600.0,
    )
    assert anom.is_anomaly is True
    assert anom.safe_price <= 600.0

    event = PricingContextEvent(
        event_id="evt_rt_1",
        timestamp=datetime.now(UTC),
        sku_id="sku_rt",
        category="electronics",
        current_price=500.0,
        base_cost=400.0,
        mrp_cap=600.0,
        competitor_price=anom.safe_price,
        inventory_on_hand=30,
    )
    decision = PriceGuardrailEngine().evaluate(
        event,
        candidate_price=950.0,
        hours_since_last_change=72.0,
    )
    assert decision.final_price <= 600.0
    assert decision.was_clamped is True
