"""CLI runner for Phase 7: Bandits, Constrained PPO/SAC/DQN, Offline RL (CQL/IQL) & OPE."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from sklearn.preprocessing import StandardScaler

from platform_core.registry import MLflowRegistryClient
from platform_core.training import load_hydra_config, set_global_seed
from pricemind.data.download import find_repo_root
from pricemind.models.bandits import (
    LinearThompsonSamplingPolicy,
    LinUCBBanditPolicy,
    evaluate_bandit_online,
)
from pricemind.models.offline_rl import (
    CQLPricingPolicy,
    IQLPricingPolicy,
    collect_logged_offline_dataset,
)
from pricemind.models.ope import evaluate_policy_off_policy
from pricemind.models.rl_agents import (
    SB3Algo,
    evaluate_constrained_policy,
    train_sb3_pricing_agent,
)
from pricemind.simulator import (
    ConstrainedPricingEnv,
    DynamicPricingMarketEnv,
    MarketConfig,
)


def run_pricemind_rl_suite(
    *,
    output_dir: Path | None = None,
    overrides: list[str] | None = None,
) -> dict[str, Any]:
    """Train & benchmark Bandits, Constrained SB3 RL, Offline RL, and OPE with 95% CIs."""
    root = find_repo_root()
    cfg_dir = root / "products" / "pricemind" / "configs"
    cfg = load_hydra_config(cfg_dir, config_name="rl", overrides=overrides or [])
    set_global_seed(cfg.seed)
    extra = cfg.model_extra or {}

    timesteps = int(extra.get("sb3_timesteps", 800 if cfg.mode == "smoke" else 4000))
    offline_epochs = int(extra.get("offline_epochs", 50 if cfg.mode == "smoke" else 120))
    n_offline_eps = int(extra.get("n_offline_episodes", 8 if cfg.mode == "smoke" else 20))
    episode_days = int(extra.get("episode_days", 45))

    out_dir = output_dir or (root / "data" / "artifacts" / "pricemind")
    out_dir.mkdir(parents=True, exist_ok=True)

    def _make_env() -> ConstrainedPricingEnv:
        return ConstrainedPricingEnv(
            DynamicPricingMarketEnv(MarketConfig(episode_days=episode_days, seed=cfg.seed))
        )

    # 1. Contextual Bandits (LinUCB & Thompson Sampling)
    linucb = LinUCBBanditPolicy(seed=cfg.seed)
    ts = LinearThompsonSamplingPolicy(seed=cfg.seed)
    bandit_results = [
        evaluate_bandit_online(_make_env(), linucb, n_episodes=3, seed=cfg.seed),
        evaluate_bandit_online(_make_env(), ts, n_episodes=3, seed=cfg.seed + 10),
    ]

    # 2. Online Constrained RL (PPO, SAC, DQN)
    online_rl_results = []
    for algo in ("ppo", "sac", "dqn"):
        algo_typed: SB3Algo = algo  # type: ignore[assignment]
        _, res = train_sb3_pricing_agent(
            algo_typed, _make_env, total_timesteps=timesteps, seed=cfg.seed
        )
        online_rl_results.append(res)

    # 3. Offline RL (CQL & IQL) trained purely from logged dataset
    logged_batch = collect_logged_offline_dataset(
        _make_env(), n_episodes=n_offline_eps, seed=cfg.seed + 50
    )
    cql = CQLPricingPolicy(seed=cfg.seed).fit_offline(logged_batch, epochs=offline_epochs)
    iql = IQLPricingPolicy(seed=cfg.seed).fit_offline(logged_batch, epochs=offline_epochs)

    offline_rl_results = [
        evaluate_constrained_policy(_make_env(), cql, seed=cfg.seed + 100),
        evaluate_constrained_policy(_make_env(), iql, seed=cfg.seed + 100),
    ]

    # 4. Off-Policy Evaluation (IPS, SNIPS, Doubly Robust with 95% CIs)
    cql_ope = evaluate_policy_off_policy(
        logged_batch,
        cql.action_probabilities(logged_batch.states),
        policy_name=cql.name,
        seed=cfg.seed,
    )
    iql_ope = evaluate_policy_off_policy(
        logged_batch,
        iql.action_probabilities(logged_batch.states),
        policy_name=iql.name,
        seed=cfg.seed + 5,
    )

    payload = {
        "bandits": [b.model_dump() for b in bandit_results],
        "online_rl": [r.model_dump() for r in online_rl_results],
        "offline_rl": [r.model_dump() for r in offline_rl_results],
        "off_policy_evaluation": [e.model_dump() for e in [*cql_ope, *iql_ope]],
    }
    (out_dir / "rl_benchmark.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    registry = MLflowRegistryClient(
        f"sqlite:///{(out_dir / 'mlflow_phase7.db').resolve().as_posix()}"
    )
    flat_metrics = (
        {
            f"profit_{r.policy_name}": r.total_profit
            for r in [*online_rl_results, *offline_rl_results]
        }
        | {f"bandit_profit_{b.policy_name}": b.mean_episode_profit for b in bandit_results}
        | {
            "cql_ope_dr": cql_ope[2].mean_step_value,
            "iql_ope_dr": iql_ope[2].mean_step_value,
        }
    )
    registry.log_sklearn_run(
        experiment_name=cfg.experiment_name,
        run_name=cfg.run_name,
        params={"timesteps": timesteps, "offline_epochs": offline_epochs, "seed": cfg.seed},
        metrics=flat_metrics,
        model=StandardScaler(),
    )
    return payload


def main() -> int:
    """CLI entrypoint for `python -m pricemind.models.train_rl`."""
    parser = argparse.ArgumentParser(description="Run PriceMind Phase 7 RL & OPE suite.")
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()
    payload = run_pricemind_rl_suite(output_dir=args.output_dir)
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
