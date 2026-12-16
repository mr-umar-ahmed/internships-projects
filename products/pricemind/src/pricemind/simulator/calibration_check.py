"""Empirical validation comparing DynamicPricingMarketEnv against Olist/M5/Retailrocket."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from pydantic import BaseModel

from pricemind.data.download import (
    find_repo_root,
    generate_synthetic_m5,
    generate_synthetic_olist,
    generate_synthetic_retailrocket,
)
from pricemind.simulator.market_env import DynamicPricingMarketEnv, MarketConfig


class SimulatorValidationReport(BaseModel):
    """Comparison of empirical dataset patterns vs calibrated Gymnasium simulator dynamics."""

    m5_empirical_elasticity: float
    sim_empirical_elasticity: float
    m5_event_lift_ratio: float
    sim_diwali_lift_ratio: float
    retailrocket_abandonment_proxy: float
    sim_mean_abandonment_rate: float
    olist_mean_delay_days: float
    passes_elasticity_sign: bool
    passes_seasonality_lift: bool
    known_non_realistic_assumptions: list[str]


def _estimate_log_log_elasticity(prices: np.ndarray, volumes: np.ndarray) -> float:
    mask = (prices > 0) & (volumes > 0)
    if mask.sum() < 5:
        return 0.0
    x = np.log(prices[mask])
    y = np.log(volumes[mask])
    if np.std(x) < 1e-8:
        return 0.0
    slope = float(np.cov(x, y, ddof=0)[0, 1] / np.var(x))
    return round(slope, 4)


def validate_simulator_against_datasets(
    fixture_dir: Path | None = None,
    *,
    seed: int = 42,
) -> SimulatorValidationReport:
    """Measure empirical price elasticity, event lift, and funnel abandonment vs simulator."""
    root = find_repo_root()
    data_dir = fixture_dir or (root / "data" / "fixtures" / "pricemind")
    if not (data_dir / "m5_synthetic.csv").exists():
        generate_synthetic_m5(data_dir, seed=seed)
    if not (data_dir / "olist_synthetic.csv").exists():
        generate_synthetic_olist(data_dir, seed=seed)
    if not (data_dir / "retailrocket_synthetic.csv").exists():
        generate_synthetic_retailrocket(data_dir, seed=seed)

    m5_df = pd.read_csv(data_dir / "m5_synthetic.csv")
    olist_df = pd.read_csv(data_dir / "olist_synthetic.csv")
    rr_df = pd.read_csv(data_dir / "retailrocket_synthetic.csv")

    # Estimate M5 elasticity per SKU (normalized by item mean) to avoid cross-SKU price-level bias
    m5_norm_p = m5_df["sell_price"] / m5_df.groupby("item_id")["sell_price"].transform("mean")
    m5_norm_q = m5_df["sales_units"] / m5_df.groupby("item_id")["sales_units"].transform(
        "mean"
    ).clip(lower=1e-6)
    m5_elasticity = _estimate_log_log_elasticity(m5_norm_p.to_numpy(), m5_norm_q.to_numpy())

    event_mean = float(m5_df.loc[m5_df["is_event_day"] == 1, "sales_units"].mean())
    reg_mean = float(m5_df.loc[m5_df["is_event_day"] == 0, "sales_units"].mean())
    m5_lift = round(event_mean / max(1e-6, reg_mean), 4)

    n_carts = int((rr_df["event"] == "addtocart").sum())
    n_tx = int((rr_df["event"] == "transaction").sum())
    rr_abandon = round(max(0.0, 1.0 - (n_tx / max(1, n_carts))), 4)
    olist_delay = round(float(olist_df["delivery_delay_days"].mean()), 4)

    # Probe simulator across random price grid to verify negative elasticity & seasonal lift
    env = DynamicPricingMarketEnv(MarketConfig(initial_inventory=5000, episode_days=60, seed=seed))
    env.reset(seed=seed)
    rng = np.random.default_rng(seed)
    sim_rows = []
    for _ in range(60):
        act = rng.uniform(-0.8, 0.8, size=(1,)).astype(np.float32)
        _, _, term, _, info = env.step(act)
        sim_rows.append(info)
        if term:
            break
    sim_df = pd.DataFrame(sim_rows)
    sim_elasticity = _estimate_log_log_elasticity(
        sim_df["price"].to_numpy(),
        sim_df["demand"].to_numpy(),
    )
    diwali_d = float(sim_df.loc[sim_df["is_diwali"], "demand"].mean())
    regular_d = float(sim_df.loc[(~sim_df["is_diwali"]) & (~sim_df["is_weekend"]), "demand"].mean())
    sim_lift = round(diwali_d / max(1e-6, regular_d), 4)
    sim_abandon = round(float(sim_df["abandonment_rate"].mean()), 4)

    return SimulatorValidationReport(
        m5_empirical_elasticity=m5_elasticity,
        sim_empirical_elasticity=sim_elasticity,
        m5_event_lift_ratio=m5_lift,
        sim_diwali_lift_ratio=sim_lift,
        retailrocket_abandonment_proxy=rr_abandon,
        sim_mean_abandonment_rate=sim_abandon,
        olist_mean_delay_days=olist_delay,
        passes_elasticity_sign=bool(sim_elasticity < 0.0 and m5_elasticity < 0.0),
        passes_seasonality_lift=bool(sim_lift > 1.05),
        known_non_realistic_assumptions=[
            "Single-SKU environment ignores cross-SKU cannibalization and basket bundling.",
            "Competitor reaction uses an autoregressive heuristic rather than strategic Nash/Bertrand play.",
            "Diwali calendar window is synthetic and not empirically grounded in US M5 or Brazilian Olist dates.",
            "Cart abandonment probability is parameterized via logistic heuristic rather than causal session clickstreams.",
        ],
    )
