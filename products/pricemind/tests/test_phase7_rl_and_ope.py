"""Tests for Phase 7 PriceMind reward hook, constrained RL, bandits, SB3, CQL/IQL, and OPE."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

from pricemind.models import (
    CQLPricingPolicy,
    IQLPricingPolicy,
    LinearThompsonSamplingPolicy,
    LinUCBBanditPolicy,
    collect_logged_offline_dataset,
    evaluate_bandit_online,
    evaluate_constrained_policy,
    evaluate_policy_off_policy,
    train_sb3_pricing_agent,
)
from pricemind.models.train_rl import main as train_rl_main
from pricemind.models.train_rl import run_pricemind_rl_suite
from pricemind.simulator import (
    ConstrainedPricingEnv,
    ConstraintConfig,
    DynamicPricingMarketEnv,
    MarketConfig,
)


def test_constrained_env_enforces_zero_violations_and_reward_todo(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = ConstrainedPricingEnv(
        DynamicPricingMarketEnv(MarketConfig(episode_days=15, seed=42)),
        constraint_config=ConstraintConfig(min_margin_pct=0.10, max_daily_change_pct=0.12),
    )
    obs, _ = env.reset(seed=42)
    assert obs.shape == (8,)

    # Extreme downward (-1) and upward (+1) actions must be projected cleanly with 0 violations
    for act_val in (-1.0, 1.0, -1.0, 1.0):
        _, reward, _, _, info = env.step(np.array([act_val], dtype=np.float32))
        assert info["constraint_violated"] is False
        assert info["was_clipped"] is True
        assert np.isfinite(reward)

    monkeypatch.setenv("USE_REFERENCE_REWARDS", "0")
    with pytest.raises(NotImplementedError, match="TODO"):
        env.step(np.array([0.0], dtype=np.float32))


def test_contextual_bandits_online_and_propensities() -> None:
    env_a = ConstrainedPricingEnv(DynamicPricingMarketEnv(MarketConfig(episode_days=20, seed=7)))
    env_b = ConstrainedPricingEnv(DynamicPricingMarketEnv(MarketConfig(episode_days=20, seed=7)))

    linucb = LinUCBBanditPolicy(seed=7)
    ts = LinearThompsonSamplingPolicy(seed=7)

    arm_u, prop_u = linucb.select_arm(np.ones(8, dtype=np.float32), explore=True)
    assert 0 <= arm_u < linucb.n_arms
    assert 0.0 < prop_u <= 1.0

    res_u = evaluate_bandit_online(env_a, linucb, n_episodes=2, seed=7)
    res_t = evaluate_bandit_online(env_b, ts, n_episodes=2, seed=7)
    assert res_u.constraint_violation_rate == 0.0
    assert res_t.constraint_violation_rate == 0.0
    assert res_u.mean_episode_profit > 0.0
    assert res_t.mean_episode_profit > 0.0


def test_sb3_ppo_sac_dqn_constrained_smoke() -> None:
    def _make_env() -> ConstrainedPricingEnv:
        return ConstrainedPricingEnv(
            DynamicPricingMarketEnv(MarketConfig(episode_days=20, seed=11))
        )

    for algo in ("ppo", "sac", "dqn"):
        _, res = train_sb3_pricing_agent(algo, _make_env, total_timesteps=160, seed=11)  # type: ignore[arg-type]
        assert res.constraint_violation_rate == 0.0
        assert res.total_revenue > 0.0


def test_offline_cql_iql_and_ope_bootstrap_cis() -> None:
    env = ConstrainedPricingEnv(DynamicPricingMarketEnv(MarketConfig(episode_days=25, seed=21)))
    batch = collect_logged_offline_dataset(env, n_episodes=4, seed=21)
    assert len(batch.states) > 20

    cql = CQLPricingPolicy(seed=21).fit_offline(batch, epochs=25)
    iql = IQLPricingPolicy(seed=21).fit_offline(batch, epochs=25)

    res_cql = evaluate_constrained_policy(env, cql, seed=22)
    res_iql = evaluate_constrained_policy(env, iql, seed=22)
    assert res_cql.constraint_violation_rate == 0.0
    assert res_iql.constraint_violation_rate == 0.0

    for policy, probs in (
        (cql.name, cql.action_probabilities(batch.states)),
        (iql.name, iql.action_probabilities(batch.states)),
    ):
        estimates = evaluate_policy_off_policy(
            batch, probs, policy_name=policy, n_bootstrap=100, seed=21
        )
        assert [e.estimator for e in estimates] == ["IPS", "SNIPS", "DoublyRobust"]
        for est in estimates:
            assert est.ci_low_95 <= est.mean_step_value <= est.ci_high_95
            assert est.effective_sample_size > 0.0


def test_run_pricemind_rl_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    payload = run_pricemind_rl_suite(
        output_dir=tmp_path,
        overrides=[
            "sb3_timesteps=160",
            "offline_epochs=20",
            "n_offline_episodes=3",
            "episode_days=20",
        ],
    )
    assert (tmp_path / "rl_benchmark.json").exists()
    assert len(payload["bandits"]) == 2
    assert len(payload["online_rl"]) == 3
    assert len(payload["offline_rl"]) == 2
    assert len(payload["off_policy_evaluation"]) == 6

    monkeypatch.setattr(sys, "argv", ["train_rl", "--output-dir", str(tmp_path)])
    assert train_rl_main() == 0
