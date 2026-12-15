"""Tests for Phase 6 PriceMind Gymnasium simulator, calibration, demand, and baselines."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from gymnasium.utils.env_checker import check_env

from platform_core.data_contracts import ContractValidationError
from pricemind.features import build_pricing_features
from pricemind.models import (
    CompetitorMatchPolicy,
    CostPlusPolicy,
    FixedPricePolicy,
    LightGBMQuantileForecaster,
    RuleBasedPolicy,
    evaluate_pricing_policy,
    evaluate_quantile_forecast,
    predict_nbeats_quantiles,
    train_nbeats_quantile,
)
from pricemind.models.train_baselines import main as train_baselines_main
from pricemind.models.train_baselines import run_pricemind_baselines
from pricemind.simulator import (
    DynamicPricingMarketEnv,
    MarketConfig,
    validate_simulator_against_datasets,
)


def test_gymnasium_env_checker_and_elasticity_physics() -> None:
    env = DynamicPricingMarketEnv(MarketConfig(initial_inventory=500, episode_days=25, seed=42))
    check_env(env, skip_render_check=True)

    # Low price should generate higher average demand than MRP-cap price (unlike legacy bug!)
    low_demands = []
    high_demands = []
    for ep in range(3):
        env.reset(seed=10 + ep)
        for _ in range(10):
            _, _, _, _, info_lo = env.step(np.array([-0.8], dtype=np.float32))
            low_demands.append(info_lo["demand"])
        env.reset(seed=10 + ep)
        for _ in range(10):
            _, _, _, _, info_hi = env.step(np.array([0.9], dtype=np.float32))
            high_demands.append(info_hi["demand"])
    assert float(np.mean(low_demands)) > float(np.mean(high_demands))


def test_simulator_validation_against_datasets(tmp_path: Path) -> None:
    report = validate_simulator_against_datasets(fixture_dir=tmp_path, seed=42)
    assert report.passes_elasticity_sign is True
    assert report.passes_seasonality_lift is True
    assert len(report.known_non_realistic_assumptions) >= 3


def test_pricing_features_rejects_prohibited_columns(monkeypatch: pytest.MonkeyPatch) -> None:
    bad_df = pd.DataFrame([{"price": 100.0, "pincode": "560001"}])
    with pytest.raises(ContractValidationError, match="pincode"):
        build_pricing_features(bad_df)

    ok_df = pd.DataFrame(
        [
            {
                "price": 900.0,
                "competitor_price": 950.0,
                "base_cost": 600.0,
                "inventory_on_hand": 100,
            }
        ]
    )
    feats = build_pricing_features(ok_df)
    assert "price_to_comp_ratio" in feats.columns
    assert "margin_ratio" in feats.columns

    monkeypatch.setenv("USE_REFERENCE_FEATURES", "0")
    no_ref = build_pricing_features(ok_df)
    assert "price_to_comp_ratio" not in no_ref.columns


def test_quantile_forecasters_monotonic_and_baselines() -> None:
    rng = np.random.default_rng(7)
    x = rng.normal(size=(120, 5))
    y = np.clip(20.0 - 4.0 * x[:, 0] + 2.0 * x[:, 1] + rng.normal(0, 1.5, size=120), 0.0, None)

    lgb = LightGBMQuantileForecaster(seed=7).fit(x[:90], y[:90])
    lq10, lq50, lq90 = lgb.predict_quantiles(x[90:])
    assert np.all(lq10 <= lq50)
    assert np.all(lq50 <= lq90)
    lgb_m = evaluate_quantile_forecast("lgb", y[90:], lq10, lq50, lq90)
    assert 0.0 <= lgb_m.interval_80_coverage <= 1.0

    nb = train_nbeats_quantile(x[:90], y[:90], epochs=20, seed=7)
    nq10, nq50, nq90 = predict_nbeats_quantiles(nb, x[90:])
    assert np.all(nq10 <= nq50)
    assert np.all(nq50 <= nq90)

    env = DynamicPricingMarketEnv(MarketConfig(episode_days=20, seed=7))
    for pol in (
        FixedPricePolicy(),
        RuleBasedPolicy(),
        CostPlusPolicy(),
        CompetitorMatchPolicy(),
    ):
        res = evaluate_pricing_policy(env, pol, seed=7)
        assert res.total_revenue > 0.0
        assert env.min_price <= res.mean_price <= env.max_price


def test_run_pricemind_baselines_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    payload = run_pricemind_baselines(
        output_dir=tmp_path,
        overrides=["n_logging_episodes=3", "episode_days=25"],
    )
    assert (tmp_path / "baselines_benchmark.json").exists()
    assert len(payload["policy_benchmarks"]) == 5
    assert len(payload["demand_forecasting"]) == 2

    monkeypatch.setattr(sys, "argv", ["train_baselines", "--output-dir", str(tmp_path)])
    assert train_baselines_main() == 0
