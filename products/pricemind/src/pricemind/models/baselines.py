"""Baseline pricing policies (fixed, rule-based, cost-plus, competitor-match, forecast-opt)."""

from __future__ import annotations

from typing import Protocol

import numpy as np
import pandas as pd
from pydantic import BaseModel

from pricemind.features import build_pricing_features
from pricemind.models.demand import LightGBMQuantileForecaster
from pricemind.simulator.market_env import DynamicPricingMarketEnv


class PricingPolicy(Protocol):
    """Interface implemented by all Phase 6–8 pricing policies."""

    name: str

    def select_price(
        self,
        obs: np.ndarray,
        env: DynamicPricingMarketEnv,
    ) -> float: ...


class PolicyEvaluationResult(BaseModel):
    """Episode rollout summary for comparing pricing policies."""

    policy_name: str
    total_revenue: float
    total_profit: float
    total_units_sold: int
    total_stockout_units: int
    mean_price: float
    days_survived: int


class FixedPricePolicy:
    """Constant reference-price baseline."""

    name = "fixed_price"

    def __init__(self, target_price: float | None = None) -> None:
        self.target_price = target_price

    def select_price(self, obs: np.ndarray, env: DynamicPricingMarketEnv) -> float:
        base = self.target_price if self.target_price is not None else env.config.reference_price
        return float(np.clip(base, env.min_price, env.max_price))


class CostPlusPolicy:
    """Cost-plus markup baseline."""

    name = "cost_plus"

    def __init__(self, markup: float = 0.55) -> None:
        self.markup = markup

    def select_price(self, obs: np.ndarray, env: DynamicPricingMarketEnv) -> float:
        price = env.config.base_cost * (1.0 + self.markup)
        return float(np.clip(price, env.min_price, env.max_price))


class CompetitorMatchPolicy:
    """Matches or slightly undercuts current competitor price within margin/MRP bounds."""

    name = "competitor_match"

    def __init__(self, undercut_ratio: float = 0.02) -> None:
        self.undercut_ratio = undercut_ratio

    def select_price(self, obs: np.ndarray, env: DynamicPricingMarketEnv) -> float:
        comp_price = float(obs[1] * env.config.reference_price)
        price = comp_price * (1.0 - self.undercut_ratio)
        return float(np.clip(price, env.min_price, env.max_price))


class RuleBasedPolicy:
    """Inventory-pressure + Diwali/weekend markup/markdown rule policy."""

    name = "rule_based"

    def select_price(self, obs: np.ndarray, env: DynamicPricingMarketEnv) -> float:
        inv_ratio = float(obs[2])
        is_weekend = bool(obs[4] > 0.5)
        is_diwali = bool(obs[5] > 0.5)
        price = env.config.reference_price
        if is_diwali:
            price *= 1.12
        elif is_weekend:
            price *= 1.05
        if inv_ratio < 0.25:
            price *= 1.10  # Throttle demand when inventory runs low
        elif inv_ratio > 0.75 and float(obs[3]) > 0.7:
            price *= 0.90  # Late-episode clearance markdown
        return float(np.clip(price, env.min_price, env.max_price))


class ForecastOptimizerPolicy:
    """Demand-forecast + grid profit optimizer bounded by inventory and MRP cap."""

    name = "forecast_optimizer"

    def __init__(
        self,
        forecaster: LightGBMQuantileForecaster,
        feature_cols: list[str],
        *,
        n_grid: int = 15,
    ) -> None:
        self.forecaster = forecaster
        self.feature_cols = feature_cols
        self.n_grid = n_grid

    def select_price(self, obs: np.ndarray, env: DynamicPricingMarketEnv) -> float:
        candidates = np.linspace(env.min_price, env.max_price, self.n_grid)
        comp_price = float(obs[1] * env.config.reference_price)
        inv_on_hand = int(round(float(obs[2] * env.config.initial_inventory)))
        is_weekend = int(obs[4] > 0.5)
        is_diwali = int(obs[5] > 0.5)

        grid_df = pd.DataFrame(
            [
                {
                    "price": float(p),
                    "competitor_price": comp_price,
                    "base_cost": env.config.base_cost,
                    "inventory_on_hand": inv_on_hand,
                    "is_weekend": is_weekend,
                    "is_diwali": is_diwali,
                    "delivery_delay_days": env.config.delivery_delay_days,
                }
                for p in candidates
            ]
        )
        feat_df = build_pricing_features(grid_df)
        _, p50, _ = self.forecaster.predict_quantiles(
            feat_df[self.feature_cols].to_numpy(dtype=float)
        )
        expected_sales = np.minimum(p50, float(max(0, inv_on_hand)))
        expected_profit = (candidates - env.config.base_cost) * expected_sales
        best_idx = int(np.argmax(expected_profit))
        return float(candidates[best_idx])


def evaluate_pricing_policy(
    env: DynamicPricingMarketEnv,
    policy: PricingPolicy,
    *,
    seed: int = 42,
) -> PolicyEvaluationResult:
    """Roll out one episode in `env` and aggregate revenue, profit, and stockouts."""
    obs, _ = env.reset(seed=seed)
    total_rev = 0.0
    total_profit = 0.0
    total_units = 0
    total_stockouts = 0
    prices: list[float] = []
    days = 0

    done = False
    while not done:
        price = policy.select_price(obs, env)
        action = env.price_to_action(price)
        obs, _, terminated, truncated, info = env.step(action)
        total_rev += float(info["revenue"])
        total_profit += float(info["profit"])
        total_units += int(info["units_sold"])
        total_stockouts += int(info["stockout_units"])
        prices.append(float(info["price"]))
        days += 1
        done = terminated or truncated

    return PolicyEvaluationResult(
        policy_name=policy.name,
        total_revenue=round(total_rev, 2),
        total_profit=round(total_profit, 2),
        total_units_sold=total_units,
        total_stockout_units=total_stockouts,
        mean_price=round(float(np.mean(prices)), 2),
        days_survived=days,
    )
