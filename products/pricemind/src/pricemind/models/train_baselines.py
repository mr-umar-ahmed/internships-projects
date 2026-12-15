"""CLI benchmark for Phase 6: simulator validation, quantile demand, and 5 baselines."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

from platform_core.registry import MLflowRegistryClient
from platform_core.training import load_hydra_config, set_global_seed
from pricemind.data.download import find_repo_root
from pricemind.features import build_pricing_features
from pricemind.models.baselines import (
    CompetitorMatchPolicy,
    CostPlusPolicy,
    FixedPricePolicy,
    ForecastOptimizerPolicy,
    PricingPolicy,
    RuleBasedPolicy,
    evaluate_pricing_policy,
)
from pricemind.models.demand import (
    LightGBMQuantileForecaster,
    evaluate_quantile_forecast,
    predict_nbeats_quantiles,
    train_nbeats_quantile,
)
from pricemind.simulator import (
    DynamicPricingMarketEnv,
    MarketConfig,
    validate_simulator_against_datasets,
)

DEMAND_FEATURE_COLS: list[str] = [
    "price",
    "competitor_price",
    "base_cost",
    "inventory_on_hand",
    "is_weekend",
    "is_diwali",
    "delivery_delay_days",
    "price_to_comp_ratio",
    "log_price",
    "margin_ratio",
    "inventory_pressure",
]


def generate_logged_market_dataset(
    *,
    n_episodes: int = 6,
    episode_days: int = 60,
    seed: int = 42,
) -> pd.DataFrame:
    """Collect exploratory market trajectories for demand forecasting and offline RL."""
    rng = np.random.default_rng(seed)
    rows: list[dict[str, Any]] = []
    for ep in range(n_episodes):
        env = DynamicPricingMarketEnv(
            MarketConfig(initial_inventory=1200, episode_days=episode_days, seed=seed + ep)
        )
        obs, _ = env.reset(seed=seed + ep)
        for _ in range(episode_days):
            act = rng.uniform(-0.85, 0.85, size=(1,)).astype(np.float32)
            inv_before = env.inventory
            comp_before = env.competitor_price
            next_obs, reward, term, _, info = env.step(act)
            rows.append(
                {
                    "episode": ep,
                    "step": int(info["day"]),
                    "sku_id": env.config.sku_id,
                    "price": float(info["price"]),
                    "competitor_price": comp_before,
                    "base_cost": env.config.base_cost,
                    "inventory_on_hand": inv_before,
                    "is_weekend": int(info["is_weekend"]),
                    "is_diwali": int(info["is_diwali"]),
                    "delivery_delay_days": env.config.delivery_delay_days,
                    "demand_units": int(info["demand"]),
                    "units_sold": int(info["units_sold"]),
                    "reward": float(reward),
                }
            )
            obs = next_obs
            if term:
                break
        _ = obs
    return build_pricing_features(pd.DataFrame(rows))


def run_pricemind_baselines(
    *,
    output_dir: Path | None = None,
    overrides: list[str] | None = None,
) -> dict[str, Any]:
    """Run simulator calibration check, demand forecasters, and all 5 baseline policies."""
    root = find_repo_root()
    cfg_dir = root / "products" / "pricemind" / "configs"
    cfg = load_hydra_config(cfg_dir, config_name="baselines", overrides=overrides or [])
    set_global_seed(cfg.seed)
    extra = cfg.model_extra or {}
    n_episodes = int(extra.get("n_logging_episodes", 6 if cfg.mode == "smoke" else 16))
    episode_days = int(extra.get("episode_days", 60))

    out_dir = output_dir or (root / "data" / "artifacts" / "pricemind")
    out_dir.mkdir(parents=True, exist_ok=True)

    validation = validate_simulator_against_datasets(seed=cfg.seed)
    logged_df = generate_logged_market_dataset(
        n_episodes=n_episodes, episode_days=episode_days, seed=cfg.seed
    )

    # Chronological train/test split by episode index (no future episode leakage)
    split_ep = max(1, int(n_episodes * 0.7))
    train_df = logged_df[logged_df["episode"] < split_ep].reset_index(drop=True)
    test_df = logged_df[logged_df["episode"] >= split_ep].reset_index(drop=True)

    x_train = train_df[DEMAND_FEATURE_COLS].to_numpy(dtype=float)
    y_train = train_df["demand_units"].to_numpy(dtype=float)
    x_test = test_df[DEMAND_FEATURE_COLS].to_numpy(dtype=float)
    y_test = test_df["demand_units"].to_numpy(dtype=float)

    lgb_forecaster = LightGBMQuantileForecaster(seed=cfg.seed).fit(x_train, y_train)
    lgb_q10, lgb_q50, lgb_q90 = lgb_forecaster.predict_quantiles(x_test)
    lgb_metrics = evaluate_quantile_forecast("lightgbm_quantile", y_test, lgb_q10, lgb_q50, lgb_q90)

    scaler = StandardScaler()
    x_train_s = scaler.fit_transform(x_train)
    x_test_s = scaler.transform(x_test)
    nbeats_model = train_nbeats_quantile(
        x_train_s, y_train, epochs=35 if cfg.mode == "smoke" else 80, seed=cfg.seed
    )
    nb_q10, nb_q50, nb_q90 = predict_nbeats_quantiles(nbeats_model, x_test_s)
    nb_metrics = evaluate_quantile_forecast("nbeats_quantile", y_test, nb_q10, nb_q50, nb_q90)

    policies: list[PricingPolicy] = [
        FixedPricePolicy(),
        RuleBasedPolicy(),
        CostPlusPolicy(),
        CompetitorMatchPolicy(),
        ForecastOptimizerPolicy(lgb_forecaster, DEMAND_FEATURE_COLS),
    ]
    eval_env = DynamicPricingMarketEnv(MarketConfig(episode_days=episode_days, seed=cfg.seed + 100))
    policy_results = [
        evaluate_pricing_policy(eval_env, pol, seed=cfg.seed + 100) for pol in policies
    ]

    payload = {
        "simulator_validation": validation.model_dump(),
        "demand_forecasting": [lgb_metrics.model_dump(), nb_metrics.model_dump()],
        "policy_benchmarks": [r.model_dump() for r in policy_results],
    }
    (out_dir / "baselines_benchmark.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )

    registry = MLflowRegistryClient(
        f"sqlite:///{(out_dir / 'mlflow_phase6.db').resolve().as_posix()}"
    )
    best_pol = max(policy_results, key=lambda r: r.total_profit)
    registry.log_sklearn_run(
        experiment_name=cfg.experiment_name,
        run_name=cfg.run_name,
        params={"n_episodes": n_episodes, "seed": cfg.seed},
        metrics={
            "lgb_pinball_loss": lgb_metrics.mean_pinball_loss,
            "nbeats_pinball_loss": nb_metrics.mean_pinball_loss,
            "best_baseline_profit": best_pol.total_profit,
        },
        model=scaler,
    )
    return payload


def main() -> int:
    """CLI entrypoint for `python -m pricemind.models.train_baselines`."""
    parser = argparse.ArgumentParser(description="Run PriceMind Phase 6 simulator & baselines.")
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()
    payload = run_pricemind_baselines(output_dir=args.output_dir)
    print(pd.DataFrame(payload["policy_benchmarks"]).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
