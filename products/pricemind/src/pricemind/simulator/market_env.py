"""Calibrated Gymnasium market simulator for dynamic pricing with elasticity and competition."""

from __future__ import annotations

from typing import Any

import gymnasium as gym
import numpy as np
from gymnasium import spaces
from pydantic import BaseModel, Field

CATEGORY_ELASTICITY: dict[str, float] = {
    "electronics": -1.8,
    "essentials": -1.1,
    "fashion_bags": -1.4,
    "home_appliances": -1.5,
}


class MarketConfig(BaseModel):
    """Parameters defining a single-SKU competitive e-commerce market episode."""

    sku_id: str = "SKU-001"
    category: str = "electronics"
    elasticity: float = Field(default=-1.6, lt=-0.05)
    base_cost: float = Field(default=600.0, gt=0.0)
    reference_price: float = Field(default=1000.0, gt=0.0)
    mrp_cap: float = Field(default=1400.0, gt=0.0)
    initial_inventory: int = Field(default=450, ge=10)
    episode_days: int = Field(default=60, ge=7)
    base_daily_demand: float = Field(default=14.0, gt=0.5)
    diwali_window: tuple[int, int] = (35, 42)
    delivery_delay_days: float = Field(default=1.5, ge=0.0)
    competitor_inertia: float = Field(default=0.75, ge=0.0, le=0.99)
    seed: int = Field(default=42, ge=0)


class DynamicPricingMarketEnv(gym.Env[np.ndarray, np.ndarray]):
    """Gymnasium environment simulating elastic demand, competitors, seasonality, and stockouts."""

    metadata = {"render_modes": []}

    def __init__(self, config: MarketConfig | None = None) -> None:
        super().__init__()
        self.config = config or MarketConfig()
        self.min_price = round(self.config.base_cost * 1.05, 2)
        self.max_price = float(self.config.mrp_cap)
        if self.min_price >= self.max_price:
            raise ValueError("base_cost * 1.05 must be strictly less than mrp_cap")

        # Continuous normalized action in [-1, 1] -> [min_price, mrp_cap]
        self.action_space = spaces.Box(
            low=np.array([-1.0], dtype=np.float32),
            high=np.array([1.0], dtype=np.float32),
            dtype=np.float32,
        )
        # 8-D bounded observation vector
        self.observation_space = spaces.Box(
            low=0.0,
            high=5.0,
            shape=(8,),
            dtype=np.float32,
        )

        self._rng = np.random.default_rng(self.config.seed)
        self.day = 0
        self.current_price = self.config.reference_price
        self.competitor_price = self.config.reference_price
        self.inventory = self.config.initial_inventory
        self.last_demand = self.config.base_daily_demand

    def action_to_price(self, action: np.ndarray | float) -> float:
        """Map normalized action in [-1, 1] to legal price in [min_price, mrp_cap]."""
        val = float(np.asarray(action, dtype=np.float32).reshape(-1)[0])
        val = float(np.clip(val, -1.0, 1.0))
        frac = (val + 1.0) / 2.0
        return round(self.min_price + frac * (self.max_price - self.min_price), 2)

    def price_to_action(self, price: float) -> np.ndarray:
        """Inverse mapping from price in [min_price, mrp_cap] to normalized action [-1, 1]."""
        clamped = float(np.clip(price, self.min_price, self.max_price))
        frac = (clamped - self.min_price) / (self.max_price - self.min_price)
        return np.array([2.0 * frac - 1.0], dtype=np.float32)

    def _seasonality_flags(self, day: int) -> tuple[bool, bool, float]:
        is_weekend = (day % 7) in {5, 6}
        lo, hi = self.config.diwali_window
        is_diwali = lo <= day <= hi
        mult = 1.0
        if is_weekend:
            mult *= 1.20
        if is_diwali:
            mult *= 1.55
        return is_weekend, is_diwali, mult

    def _get_obs(self) -> np.ndarray:
        is_weekend, is_diwali, _ = self._seasonality_flags(self.day)
        obs = np.array(
            [
                np.clip(self.current_price / self.config.reference_price, 0.0, 5.0),
                np.clip(self.competitor_price / self.config.reference_price, 0.0, 5.0),
                np.clip(self.inventory / max(1, self.config.initial_inventory), 0.0, 5.0),
                np.clip(self.day / max(1, self.config.episode_days), 0.0, 5.0),
                1.0 if is_weekend else 0.0,
                1.0 if is_diwali else 0.0,
                np.clip(self.config.delivery_delay_days / 10.0, 0.0, 5.0),
                np.clip(self.last_demand / max(1.0, self.config.base_daily_demand * 2.0), 0.0, 5.0),
            ],
            dtype=np.float32,
        )
        return obs

    def reset(
        self,
        *,
        seed: int | None = None,
        options: dict[str, Any] | None = None,
    ) -> tuple[np.ndarray, dict[str, Any]]:
        super().reset(seed=seed)
        if seed is not None:
            self._rng = np.random.default_rng(seed)
        self.day = 0
        self.current_price = float(
            np.clip(self.config.reference_price, self.min_price, self.max_price)
        )
        self.competitor_price = self.current_price * float(self._rng.uniform(0.96, 1.04))
        self.inventory = self.config.initial_inventory
        self.last_demand = self.config.base_daily_demand
        return self._get_obs(), {"day": 0, "inventory": self.inventory}

    def step(
        self,
        action: np.ndarray,
    ) -> tuple[np.ndarray, float, bool, bool, dict[str, Any]]:
        prev_price = self.current_price
        price = self.action_to_price(action)
        is_weekend, is_diwali, season_mult = self._seasonality_flags(self.day)

        # Heterogeneous segment mix (value-sensitive vs convenience) shifts effective elasticity slightly
        segment_shock = float(self._rng.normal(0.0, 0.08))
        eff_elasticity = self.config.elasticity + segment_shock

        own_effect = (price / self.config.reference_price) ** eff_elasticity
        comp_effect = (price / max(1.0, self.competitor_price)) ** (-0.45)
        raw_intent = self.config.base_daily_demand * season_mult * own_effect * comp_effect

        # Delivery delay & steep relative price drive cart abandonment
        price_premium = max(0.0, price / max(1.0, self.competitor_price) - 1.0)
        abandon_logit = -2.2 + 0.25 * self.config.delivery_delay_days + 2.0 * price_premium
        abandon_prob = float(1.0 / (1.0 + np.exp(-abandon_logit)))
        effective_mean_demand = max(0.0, raw_intent * (1.0 - abandon_prob))

        realized_demand = int(self._rng.poisson(effective_mean_demand))
        units_sold = min(realized_demand, self.inventory)
        stockout_units = max(0, realized_demand - units_sold)

        self.inventory -= units_sold
        self.last_demand = float(realized_demand)
        self.current_price = price

        # Competitor reacts with inertia and cost floor
        comp_target = max(self.min_price, price * float(self._rng.uniform(0.97, 1.02)))
        alpha = self.config.competitor_inertia
        self.competitor_price = round(
            float(
                np.clip(
                    alpha * self.competitor_price + (1.0 - alpha) * comp_target,
                    self.min_price,
                    self.max_price,
                )
            ),
            2,
        )

        revenue = price * units_sold
        profit = (price - self.config.base_cost) * units_sold
        stockout_penalty = 0.25 * (price - self.config.base_cost) * stockout_units
        volatility_penalty = 0.05 * abs(price - prev_price)
        reward = float(profit - stockout_penalty - volatility_penalty)

        self.day += 1
        terminated = self.day >= self.config.episode_days or self.inventory <= 0
        truncated = False

        info: dict[str, Any] = {
            "day": self.day - 1,
            "price": price,
            "competitor_price": self.competitor_price,
            "demand": realized_demand,
            "units_sold": units_sold,
            "stockout_units": stockout_units,
            "revenue": round(revenue, 2),
            "profit": round(profit, 2),
            "abandonment_rate": round(abandon_prob, 4),
            "inventory_remaining": self.inventory,
            "is_diwali": is_diwali,
            "is_weekend": is_weekend,
        }
        return self._get_obs(), reward, terminated, truncated, info
