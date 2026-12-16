"""Pydantic DTOs and Pandera schemas for PriceMind (ethical dynamic pricing)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

import pandera.pandas as pa
from pydantic import BaseModel, ConfigDict, Field, model_validator

PROHIBITED_PRICING_ATTRIBUTES: set[str] = {
    "gender",
    "sex",
    "race",
    "ethnicity",
    "religion",
    "caste",
    "pincode",
    "postal_code",
    "zip_code",
    "age",
    "disability",
}


class PricingContextEvent(BaseModel):
    """Input context for a SKU pricing decision with strict MRP and non-discrimination rules."""

    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=1, max_length=64)
    timestamp: datetime
    sku_id: str = Field(min_length=1, max_length=64)
    category: str = Field(min_length=1, max_length=64)
    base_cost: float = Field(ge=0.0)
    mrp_cap: float = Field(gt=0.0)
    current_price: float = Field(gt=0.0)
    competitor_price: float | None = Field(default=None, gt=0.0)
    inventory_on_hand: int = Field(ge=0)
    days_to_expiry: int | None = Field(default=None, ge=0)
    seasonality_tag: Literal["regular", "weekend", "diwali_peak", "clearance"] = "regular"
    segment_elasticity_tier: Literal["value_sensitive", "balanced", "convenience"] = "balanced"

    @model_validator(mode="after")
    def _validate_price_and_margin_bounds(self) -> PricingContextEvent:
        if self.current_price > self.mrp_cap:
            raise ValueError("current_price cannot exceed legal mrp_cap")
        if self.base_cost > self.mrp_cap:
            raise ValueError("base_cost cannot exceed legal mrp_cap")
        return self


class PriceRecommendation(BaseModel):
    """Output contract returned by PriceMind pricing policies."""

    model_config = ConfigDict(extra="forbid")

    sku_id: str
    recommended_price: float = Field(gt=0.0)
    lower_bound: float = Field(gt=0.0)
    upper_bound: float = Field(gt=0.0)
    policy_name: str
    explanation_drivers: dict[str, float] = Field(default_factory=dict)
    requires_human_approval: bool = False

    @model_validator(mode="after")
    def _validate_bounds(self) -> PriceRecommendation:
        if not (self.lower_bound <= self.recommended_price <= self.upper_bound):
            raise ValueError("recommended_price must lie within [lower_bound, upper_bound]")
        return self


OLIST_ORDER_ITEM_SCHEMA = pa.DataFrameSchema(
    columns={
        "order_id": pa.Column(str),
        "product_id": pa.Column(str),
        "category": pa.Column(str),
        "price": pa.Column(float, checks=pa.Check.gt(0), coerce=True),
        "freight_value": pa.Column(float, checks=pa.Check.ge(0), coerce=True),
        "order_purchase_timestamp": pa.Column(str),
        "delivery_delay_days": pa.Column(float, coerce=True),
    },
    strict=False,
)


M5_DEMAND_SCHEMA = pa.DataFrameSchema(
    columns={
        "item_id": pa.Column(str),
        "store_id": pa.Column(str),
        "cat_id": pa.Column(str),
        "date": pa.Column(str),
        "sell_price": pa.Column(float, checks=pa.Check.gt(0), coerce=True),
        "sales_units": pa.Column(int, checks=pa.Check.ge(0), coerce=True),
        "is_event_day": pa.Column(int, checks=pa.Check.isin([0, 1]), coerce=True),
    },
    strict=False,
)


RETAILROCKET_EVENT_SCHEMA = pa.DataFrameSchema(
    columns={
        "timestamp_ms": pa.Column(int, checks=pa.Check.gt(0), coerce=True),
        "visitor_id": pa.Column(str),
        "event": pa.Column(str, checks=pa.Check.isin(["view", "addtocart", "transaction"])),
        "item_id": pa.Column(str),
    },
    strict=False,
)


MARKET_TRAJECTORY_SCHEMA = pa.DataFrameSchema(
    columns={
        "step": pa.Column(int, checks=pa.Check.ge(0), coerce=True),
        "sku_id": pa.Column(str),
        "price": pa.Column(float, checks=pa.Check.gt(0), coerce=True),
        "competitor_price": pa.Column(float, checks=pa.Check.gt(0), coerce=True),
        "demand_units": pa.Column(int, checks=pa.Check.ge(0), coerce=True),
        "inventory_on_hand": pa.Column(int, checks=pa.Check.ge(0), coerce=True),
        "reward": pa.Column(float, coerce=True),
        "propensity": pa.Column(float, checks=pa.Check.in_range(0.0, 1.0), coerce=True),
    },
    strict=False,
)
