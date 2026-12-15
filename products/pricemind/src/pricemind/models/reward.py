"""Reward design layer for PriceMind RL with `# TODO(umar):` customization hook."""

from __future__ import annotations

import os
from typing import Any

from pydantic import BaseModel, Field


class RewardConfig(BaseModel):
    """Weights shaping the multi-objective pricing reward."""

    profit_weight: float = Field(default=1.0, ge=0.0)
    ltv_weight: float = Field(default=0.15, ge=0.0)
    churn_penalty_weight: float = Field(default=0.25, ge=0.0)
    fairness_penalty_weight: float = Field(default=0.20, ge=0.0)
    stockout_penalty_weight: float = Field(default=0.25, ge=0.0)


def compute_pricing_reward(
    info: dict[str, Any],
    *,
    base_cost: float,
    reference_price: float,
    prev_price: float,
    config: RewardConfig | None = None,
) -> float:
    """Compute shaped RL reward balancing profit, LTV, churn, stockouts, and price fairness.

    Formula:
        ``reward = profit + ltv_bonus - churn_penalty - fairness_penalty - stockout_penalty``

    Args:
        info: Market step info dictionary from ``DynamicPricingMarketEnv.step``.
        base_cost: Unit SKU cost.
        reference_price: Anchor reference price for scaling penalties.
        prev_price: Previous step's price.
        config: Optional ``RewardConfig`` weights.

    Returns:
        Scalar float reward for RL/bandit updates.
    """
    cfg = config or RewardConfig()
    profit = float(info["profit"])
    price = float(info["price"])
    comp_price = float(info["competitor_price"])
    units_sold = int(info["units_sold"])
    stockout_units = int(info["stockout_units"])
    abandonment_rate = float(info["abandonment_rate"])

    # TODO(umar): Customize your multi-objective RL pricing reward here!
    # Components available from `info`:
    #   - `profit`: (price - base_cost) * units_sold
    #   - Long-term customer value (LTV): reward repeat satisfaction when abandonment is low
    #     and price is competitive relative to `comp_price`.
    #   - Churn penalty: penalize high abandonment_rate and aggressive price spikes above comp_price.
    #   - Fairness / stability penalty: penalize erratic day-to-day price swings |price - prev_price|.
    #   - Stockout penalty: penalize lost demand `stockout_units * (price - base_cost)`.
    # Set USE_REFERENCE_REWARDS=0 when testing your own reward function!
    if os.getenv("USE_REFERENCE_REWARDS", "1") == "1":
        competitiveness = max(0.0, 1.0 - max(0.0, price / max(1.0, comp_price) - 1.0))
        ltv_bonus = (
            cfg.ltv_weight
            * units_sold
            * reference_price
            * 0.05
            * competitiveness
            * (1.0 - abandonment_rate)
        )
        price_shock_ratio = max(0.0, (price - comp_price) / max(1.0, comp_price))
        churn_penalty = (
            cfg.churn_penalty_weight * reference_price * (abandonment_rate + price_shock_ratio)
        )
        daily_swing_ratio = abs(price - prev_price) / max(1.0, reference_price)
        fairness_penalty = cfg.fairness_penalty_weight * reference_price * daily_swing_ratio
        stockout_penalty = (
            cfg.stockout_penalty_weight * max(0.0, price - base_cost) * stockout_units
        )
        return float(
            cfg.profit_weight * profit
            + ltv_bonus
            - churn_penalty
            - fairness_penalty
            - stockout_penalty
        )

    raise NotImplementedError(
        "Custom pricing reward not implemented; fill in TODO(umar) or set USE_REFERENCE_REWARDS=1"
    )
