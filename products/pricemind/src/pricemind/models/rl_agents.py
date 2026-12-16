"""Online Deep RL agents (PPO, SAC, DQN via Stable-Baselines3) under constraints."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel
from stable_baselines3 import DQN, PPO, SAC

from platform_core.training import set_global_seed
from pricemind.simulator.constrained_env import (
    DEFAULT_PRICE_MULTIPLIERS,
    ConstrainedPricingEnv,
    DiscretePricingEnvWrapper,
)

SB3Algo = Literal["ppo", "sac", "dqn"]


class RLEvaluationResult(BaseModel):
    """Evaluation summary for online or offline RL policies."""

    policy_name: str
    total_revenue: float
    total_profit: float
    total_units_sold: int
    total_stockout_units: int
    mean_price: float
    mean_step_reward: float
    clipped_fraction: float
    constraint_violation_rate: float
    days_survived: int


class SB3PricingPolicy:
    """Adapter exposing a trained SB3 PPO/SAC/DQN policy with unified price prediction."""

    def __init__(
        self,
        algo: SB3Algo,
        model: Any,
        *,
        multipliers: tuple[float, ...] = DEFAULT_PRICE_MULTIPLIERS,
    ) -> None:
        self.algo = algo
        self.name = f"sb3_{algo}"
        self.model = model
        self.multipliers = multipliers

    def select_action_for_env(self, obs: np.ndarray) -> np.ndarray | int:
        action, _ = self.model.predict(obs, deterministic=True)
        if self.algo == "dqn":
            return int(np.asarray(action).item())
        return np.asarray(action, dtype=np.float32).reshape(1)

    def select_price(self, obs: np.ndarray, env: ConstrainedPricingEnv) -> float:
        act = self.select_action_for_env(obs)
        if isinstance(act, int):
            return float(env.market_env.config.reference_price * self.multipliers[act])
        return env.market_env.action_to_price(act)


def evaluate_constrained_policy(
    env: ConstrainedPricingEnv,
    policy: SB3PricingPolicy | Any,
    *,
    seed: int = 42,
) -> RLEvaluationResult:
    """Evaluate any policy in `ConstrainedPricingEnv` and audit constraint violations."""
    obs, _ = env.reset(seed=seed)
    rev = 0.0
    profit = 0.0
    units = 0
    stockouts = 0
    prices: list[float] = []
    rewards: list[float] = []
    done = False

    while not done:
        price = float(policy.select_price(obs, env))
        action = env.market_env.price_to_action(price)
        obs, reward, terminated, truncated, info = env.step(action)
        rev += float(info["revenue"])
        profit += float(info["profit"])
        units += int(info["units_sold"])
        stockouts += int(info["stockout_units"])
        prices.append(float(info["price"]))
        rewards.append(float(reward))
        done = terminated or truncated

    return RLEvaluationResult(
        policy_name=str(policy.name),
        total_revenue=round(rev, 2),
        total_profit=round(profit, 2),
        total_units_sold=units,
        total_stockout_units=stockouts,
        mean_price=round(float(np.mean(prices)), 2),
        mean_step_reward=round(float(np.mean(rewards)), 2),
        clipped_fraction=round(env.clipped_steps / max(1, env.total_steps), 4),
        constraint_violation_rate=round(env.violation_count / max(1, env.total_steps), 4),
        days_survived=len(prices),
    )


def train_sb3_pricing_agent(
    algo: SB3Algo,
    make_env: Callable[[], ConstrainedPricingEnv],
    *,
    total_timesteps: int = 1200,
    seed: int = 42,
) -> tuple[SB3PricingPolicy, RLEvaluationResult]:
    """Train PPO, SAC, or DQN on CPU inside `ConstrainedPricingEnv`."""
    set_global_seed(seed)
    base_env = make_env()

    if algo == "ppo":
        model: Any = PPO(
            "MlpPolicy",
            base_env,
            learning_rate=3e-4,
            n_steps=min(128, max(32, total_timesteps // 4)),
            batch_size=32,
            n_epochs=4,
            seed=seed,
            device="cpu",
            verbose=0,
        )
    elif algo == "sac":
        model = SAC(
            "MlpPolicy",
            base_env,
            learning_rate=3e-4,
            buffer_size=2000,
            learning_starts=min(100, total_timesteps // 4),
            batch_size=32,
            seed=seed,
            device="cpu",
            verbose=0,
        )
    elif algo == "dqn":
        disc_env = DiscretePricingEnvWrapper(base_env)
        model = DQN(
            "MlpPolicy",
            disc_env,
            learning_rate=5e-4,
            buffer_size=2000,
            learning_starts=min(100, total_timesteps // 4),
            batch_size=32,
            seed=seed,
            device="cpu",
            verbose=0,
        )
    else:
        raise ValueError(f"Unsupported SB3 algorithm: {algo}")

    model.learn(total_timesteps=total_timesteps)
    policy = SB3PricingPolicy(algo=algo, model=model)
    eval_env = make_env()
    eval_res = evaluate_constrained_policy(eval_env, policy, seed=seed + 100)
    return policy, eval_res
