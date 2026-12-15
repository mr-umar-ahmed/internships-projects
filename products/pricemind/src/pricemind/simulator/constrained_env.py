"""Constrained RL environment wrappers enforcing margin floor, daily delta, and MRP caps."""

from __future__ import annotations

from typing import Any

import gymnasium as gym
import numpy as np
from gymnasium import spaces
from pydantic import BaseModel, Field

from pricemind.models.reward import RewardConfig, compute_pricing_reward
from pricemind.simulator.market_env import DynamicPricingMarketEnv

DEFAULT_PRICE_MULTIPLIERS: tuple[float, ...] = (0.80, 0.90, 0.95, 1.00, 1.05, 1.10, 1.20)


class ConstraintConfig(BaseModel):
    """Hard business and legal pricing guardrails enforced at every step."""

    min_margin_pct: float = Field(default=0.08, ge=0.0, le=0.8)
    max_daily_change_pct: float = Field(default=0.15, gt=0.0, le=1.0)
    min_inventory_reserve: int = Field(default=0, ge=0)


class ConstrainedPricingEnv(gym.Wrapper[np.ndarray, np.ndarray, np.ndarray, np.ndarray]):
    """Projects raw RL actions onto hard margin, daily delta, and MRP bounds."""

    def __init__(
        self,
        env: DynamicPricingMarketEnv,
        *,
        constraint_config: ConstraintConfig | None = None,
        reward_config: RewardConfig | None = None,
    ) -> None:
        super().__init__(env)
        self.market_env = env
        self.constraint_config = constraint_config or ConstraintConfig()
        self.reward_config = reward_config or RewardConfig()
        self.total_steps = 0
        self.clipped_steps = 0
        self.violation_count = 0

    def feasible_price_bounds(self, prev_price: float) -> tuple[float, float]:
        """Compute legal `[low, high]` price interval for the current step."""
        margin_floor = self.market_env.config.base_cost * (
            1.0 + self.constraint_config.min_margin_pct
        )
        delta_low = prev_price * (1.0 - self.constraint_config.max_daily_change_pct)
        delta_high = prev_price * (1.0 + self.constraint_config.max_daily_change_pct)

        low = min(
            self.market_env.max_price,
            max(self.market_env.min_price, margin_floor, delta_low),
        )
        high = max(low, min(self.market_env.max_price, delta_high))
        return round(low, 2), round(high, 2)

    def reset(
        self,
        *,
        seed: int | None = None,
        options: dict[str, Any] | None = None,
    ) -> tuple[np.ndarray, dict[str, Any]]:
        self.total_steps = 0
        self.clipped_steps = 0
        self.violation_count = 0
        return self.market_env.reset(seed=seed, options=options)

    def step(
        self,
        action: np.ndarray,
    ) -> tuple[np.ndarray, float, bool, bool, dict[str, Any]]:
        prev_price = self.market_env.current_price
        raw_price = self.market_env.action_to_price(action)
        low, high = self.feasible_price_bounds(prev_price)
        safe_price = float(np.clip(raw_price, low, high))
        was_clipped = not np.isclose(raw_price, safe_price, atol=1e-2)

        safe_action = self.market_env.price_to_action(safe_price)
        obs, _, terminated, truncated, info = self.market_env.step(safe_action)

        # Verify zero hard constraint violations post-projection
        actual_price = float(info["price"])
        margin_floor = self.market_env.config.base_cost * (
            1.0 + self.constraint_config.min_margin_pct
        )
        margin_ok = actual_price + 1e-2 >= min(self.market_env.max_price, margin_floor)
        mrp_ok = actual_price <= self.market_env.max_price + 1e-2
        delta_ok = (low - 1e-2) <= actual_price <= (high + 1e-2)
        violated = not (margin_ok and mrp_ok and delta_ok)

        self.total_steps += 1
        if was_clipped:
            self.clipped_steps += 1
        if violated:
            self.violation_count += 1

        shaped_reward = compute_pricing_reward(
            info,
            base_cost=self.market_env.config.base_cost,
            reference_price=self.market_env.config.reference_price,
            prev_price=prev_price,
            config=self.reward_config,
        )

        if self.market_env.inventory <= self.constraint_config.min_inventory_reserve:
            terminated = True

        info["raw_requested_price"] = raw_price
        info["was_clipped"] = was_clipped
        info["constraint_violated"] = violated
        info["feasible_low"] = low
        info["feasible_high"] = high
        info["shaped_reward"] = round(shaped_reward, 4)
        return obs, shaped_reward, terminated, truncated, info


class DiscretePricingEnvWrapper(gym.ActionWrapper[np.ndarray, Any, np.ndarray]):
    """Discrete price-multiplier wrapper over ConstrainedPricingEnv for DQN & Bandits."""

    def __init__(
        self,
        env: ConstrainedPricingEnv,
        *,
        multipliers: tuple[float, ...] = DEFAULT_PRICE_MULTIPLIERS,
    ) -> None:
        super().__init__(env)
        self.constrained_env = env
        self.multipliers = multipliers
        self.action_space = spaces.Discrete(len(multipliers))

    def action(self, act: int) -> np.ndarray:
        mult = self.multipliers[int(act)]
        target_price = self.constrained_env.market_env.config.reference_price * mult
        return self.constrained_env.market_env.price_to_action(target_price)
