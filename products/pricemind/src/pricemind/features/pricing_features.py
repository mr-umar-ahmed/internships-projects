"""Pricing & demand feature engineering with `# TODO(umar):` hook and ethics guard."""

from __future__ import annotations

import os

import numpy as np
import pandas as pd

from platform_core.data_contracts import (
    PROHIBITED_PRICING_ATTRIBUTES,
    reject_prohibited_columns,
)


def build_pricing_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create non-discriminatory pricing & demand forecasting features.

    Strictly rejects protected or proxy attributes (e.g., ``pincode``, ``gender``).
    """
    reject_prohibited_columns(df.columns, PROHIBITED_PRICING_ATTRIBUTES, "pricemind_features")
    out = df.copy()

    # TODO(umar): Implement domain-specific demand & elasticity features here!
    # Suggested high-signal features (strictly non-discriminatory, zero future leakage):
    #   - `price_to_comp_ratio = price / np.maximum(competitor_price, 1.0)`
    #   - `log_price = np.log(np.maximum(price, 1.0))`
    #   - `margin_ratio = (price - base_cost) / np.maximum(price, 1.0)`
    #   - `inventory_pressure = np.clip(inventory_on_hand / 200.0, 0.0, 3.0)`
    # Set USE_REFERENCE_FEATURES=0 when testing your own custom pricing features.
    if os.getenv("USE_REFERENCE_FEATURES", "1") == "1":
        if {"price", "competitor_price"}.issubset(out.columns):
            out["price_to_comp_ratio"] = out["price"] / np.maximum(out["competitor_price"], 1.0)
        if "price" in out.columns:
            out["log_price"] = np.log(np.maximum(out["price"], 1.0))
        if {"price", "base_cost"}.issubset(out.columns):
            out["margin_ratio"] = (out["price"] - out["base_cost"]) / np.maximum(out["price"], 1.0)
        if "inventory_on_hand" in out.columns:
            out["inventory_pressure"] = np.clip(out["inventory_on_hand"] / 200.0, 0.0, 3.0)

    return out
