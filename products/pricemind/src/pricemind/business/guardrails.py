"""Price guardrails engine (Indian MRP caps, margin floors, cooldowns) and expiry markdown."""

from __future__ import annotations

import numpy as np
from pydantic import BaseModel, Field

from platform_core.data_contracts import PricingContextEvent


class GuardrailConfig(BaseModel):
    """Legal, margin, and operational bounds applied to every candidate price."""

    min_margin_pct: float = Field(default=0.08, ge=0.0, le=0.8)
    max_daily_change_pct: float = Field(default=0.15, gt=0.0, le=1.0)
    human_approval_threshold_pct: float = Field(default=0.10, gt=0.0, le=1.0)
    cooldown_hours: float = Field(default=12.0, ge=0.0)
    brand_floor_ratio_of_mrp: float = Field(default=0.45, ge=0.0, le=0.95)


class GuardrailDecision(BaseModel):
    """Outcome of passing a raw model price through PriceMind's guardrail engine."""

    sku_id: str
    raw_price: float
    final_price: float
    lower_bound: float
    upper_bound: float
    was_clamped: bool
    triggered_rules: list[str]
    requires_human_approval: bool


class PriceGuardrailEngine:
    """Enforces legal MRP caps, margin floors, brand floors, cooldowns, and approval gates."""

    def __init__(self, config: GuardrailConfig | None = None) -> None:
        self.config = config or GuardrailConfig()

    def evaluate(
        self,
        event: PricingContextEvent,
        candidate_price: float,
        *,
        hours_since_last_change: float = 24.0,
    ) -> GuardrailDecision:
        """Clamp `candidate_price` to legal/business bounds and report triggered rules."""
        triggered: list[str] = []

        if hours_since_last_change < self.config.cooldown_hours:
            triggered.append("cooldown_hold")
            return GuardrailDecision(
                sku_id=event.sku_id,
                raw_price=round(candidate_price, 2),
                final_price=round(event.current_price, 2),
                lower_bound=round(event.current_price, 2),
                upper_bound=round(event.current_price, 2),
                was_clamped=not np.isclose(candidate_price, event.current_price, atol=1e-2),
                triggered_rules=triggered,
                requires_human_approval=False,
            )

        margin_floor = event.base_cost * (1.0 + self.config.min_margin_pct)
        brand_floor = event.mrp_cap * self.config.brand_floor_ratio_of_mrp
        delta_low = event.current_price * (1.0 - self.config.max_daily_change_pct)
        delta_high = event.current_price * (1.0 + self.config.max_daily_change_pct)

        low = min(event.mrp_cap, max(margin_floor, brand_floor, delta_low))
        high = max(low, min(event.mrp_cap, delta_high))
        final_price = float(np.clip(candidate_price, low, high))

        if candidate_price > event.mrp_cap:
            triggered.append("mrp_cap")
        elif candidate_price > high:
            triggered.append("max_daily_increase")

        if candidate_price < margin_floor:
            triggered.append("margin_floor")
        elif candidate_price < brand_floor:
            triggered.append("brand_floor")
        elif candidate_price < low:
            triggered.append("max_daily_decrease")

        pct_move = abs(final_price - event.current_price) / max(1e-6, event.current_price)
        needs_approval = pct_move > self.config.human_approval_threshold_pct
        if needs_approval:
            triggered.append("human_approval_required")

        return GuardrailDecision(
            sku_id=event.sku_id,
            raw_price=round(candidate_price, 2),
            final_price=round(final_price, 2),
            lower_bound=round(low, 2),
            upper_bound=round(high, 2),
            was_clamped=not np.isclose(candidate_price, final_price, atol=1e-2),
            triggered_rules=triggered,
            requires_human_approval=needs_approval,
        )


def compute_expiry_markdown_price(
    *,
    base_price: float,
    base_cost: float,
    mrp_cap: float,
    days_to_expiry: int | None,
    inventory_on_hand: int,
    target_daily_velocity: float = 5.0,
) -> float:
    """Compute inventory & perishability-aware clearance price floored safely above cost."""
    floor_price = min(mrp_cap, base_cost * 1.02)
    discount = 0.0

    if days_to_expiry is not None:
        if days_to_expiry <= 3:
            discount = max(discount, 0.35)
        elif days_to_expiry <= 7:
            discount = max(discount, 0.22)
        elif days_to_expiry <= 14:
            discount = max(discount, 0.12)

    days_of_supply = inventory_on_hand / max(0.5, target_daily_velocity)
    if days_of_supply > 30.0:
        discount = max(discount, 0.18)
    elif days_of_supply > 15.0:
        discount = max(discount, 0.08)

    markdown = base_price * (1.0 - discount)
    return round(float(np.clip(markdown, floor_price, mrp_cap)), 2)
