"""Trained LightGBM quantile demand predictor for PriceMind quote optimization."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import numpy as np

from platform_core.data_contracts import PricingContextEvent
from pricemind.business import compute_expiry_markdown_price
from pricemind.models import LightGBMQuantileForecaster


def _event_to_feature_row(event: PricingContextEvent, candidate_price: float) -> np.ndarray:
    comp = float(event.competitor_price or event.current_price)
    ratio = candidate_price / max(1.0, comp)
    is_diwali = 1.0 if event.seasonality_tag == "diwali_peak" else 0.0
    is_weekend = 1.0 if event.seasonality_tag == "weekend" else 0.0
    inv_norm = min(3.0, event.inventory_on_hand / 200.0)
    return np.array(
        [[candidate_price, comp, ratio, is_diwali, is_weekend, inv_norm]],
        dtype=np.float64,
    )


def train_and_save_demand_forecaster(output_dir: str | Path, *, seed: int = 42) -> Path:
    """Train a LightGBM quantile demand forecaster on iso-elastic simulator data."""
    rng = np.random.default_rng(seed)
    n = 900
    comp = rng.uniform(700.0, 1400.0, size=n)
    price = comp * rng.uniform(0.75, 1.25, size=n)
    ratio = price / np.maximum(comp, 1.0)
    is_diwali = rng.binomial(1, 0.15, size=n).astype(float)
    is_weekend = rng.binomial(1, 0.28, size=n).astype(float)
    inv_norm = rng.uniform(0.05, 1.5, size=n)

    demand = 18.0 * np.power(950.0 / np.maximum(price, 100.0), 1.6) * (
        1.0 + 0.35 * is_diwali + 0.12 * is_weekend
    ) * np.exp(-0.4 * (ratio - 1.0)) + rng.normal(0.0, 1.2, size=n)
    demand = np.clip(demand, 0.5, None)
    x = np.column_stack([price, comp, ratio, is_diwali, is_weekend, inv_norm])

    forecaster = LightGBMQuantileForecaster(seed=seed).fit(x, demand)
    out_dir_path = Path(output_dir)
    out_dir_path.mkdir(parents=True, exist_ok=True)
    model_path = out_dir_path / "demand_forecaster.joblib"
    joblib.dump(forecaster, model_path)
    return model_path


class PriceMindServingPredictor:
    """Optimizes candidate price via trained LightGBM demand quantiles when present."""

    def __init__(self, artifacts_dir: str | Path | None = None) -> None:
        base_dir = Path(artifacts_dir) if artifacts_dir else Path("data/artifacts/pricemind")
        model_path = base_dir / "demand_forecaster.joblib"
        self.forecaster: LightGBMQuantileForecaster | None = (
            joblib.load(model_path) if model_path.exists() else None
        )

    def propose_price_and_curve(
        self,
        event: PricingContextEvent,
        *,
        lower_bound: float,
        upper_bound: float,
    ) -> tuple[float, list[dict[str, float]], str]:
        """Return `(candidate_price, elasticity_curve_points, model_source)`."""
        if event.days_to_expiry is not None and event.days_to_expiry <= 14:
            exp_price = compute_expiry_markdown_price(
                base_price=event.current_price,
                base_cost=event.base_cost,
                mrp_cap=event.mrp_cap,
                days_to_expiry=event.days_to_expiry,
                inventory_on_hand=event.inventory_on_hand,
            )
            grid = np.linspace(lower_bound, upper_bound, 9)
            curve = [
                {
                    "price": round(float(p), 2),
                    "expected_demand": round(
                        18.0 * (event.current_price / max(1.0, float(p))) ** 1.6, 2
                    ),
                    "expected_profit": round(
                        (float(p) - event.base_cost)
                        * (18.0 * (event.current_price / max(1.0, float(p))) ** 1.6),
                        2,
                    ),
                }
                for p in grid
            ]
            return round(exp_price, 2), curve, "expiry_markdown_policy"

        grid = np.linspace(lower_bound, upper_bound, 9)
        if self.forecaster is not None:
            rows = np.vstack([_event_to_feature_row(event, float(p)) for p in grid])
            _, q50, _ = self.forecaster.predict_quantiles(rows)
            profits = (grid - event.base_cost) * q50
            best_idx = int(np.argmax(profits))
            curve = [
                {
                    "price": round(float(p), 2),
                    "expected_demand": round(float(d), 2),
                    "expected_profit": round(float(prof), 2),
                }
                for p, d, prof in zip(grid, q50, profits, strict=True)
            ]
            return round(float(grid[best_idx]), 2), curve, "lightgbm_quantile"

        base = event.current_price
        if event.seasonality_tag == "diwali_peak":
            base *= 1.12
        elif event.seasonality_tag == "weekend":
            base *= 1.05
        elif event.seasonality_tag == "clearance":
            base *= 0.88
        if event.competitor_price is not None:
            base = 0.65 * base + 0.35 * event.competitor_price
        if event.inventory_on_hand < 15:
            base *= 1.06

        curve_fallback: list[dict[str, float]] = []
        for p in grid:
            dem = 18.0 * (event.current_price / max(1.0, float(p))) ** 1.6
            prof = (float(p) - event.base_cost) * dem
            curve_fallback.append(
                {
                    "price": round(float(p), 2),
                    "expected_demand": round(dem, 2),
                    "expected_profit": round(prof, 2),
                }
            )
        return round(float(base), 2), curve_fallback, "elasticity_heuristic"


def build_cache_key_for_event(event: PricingContextEvent) -> str:
    """Return a deterministic Redis/TTL cache key for a SKU pricing event."""
    return f"pricemind:quote:{event.sku_id}:{event.current_price}:{event.seasonality_tag}"


def serialize_quote_summary(payload: dict[str, Any]) -> str:
    """Serialize quote dict cleanly when caching responses."""
    import json

    return json.dumps(payload, default=str)
