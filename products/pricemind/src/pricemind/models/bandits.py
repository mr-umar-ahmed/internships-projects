"""Contextual bandits (LinUCB & Thompson Sampling) with exploration propensity logging."""

from __future__ import annotations

import numpy as np
from pydantic import BaseModel

from pricemind.simulator.constrained_env import (
    DEFAULT_PRICE_MULTIPLIERS,
    ConstrainedPricingEnv,
)


class BanditEvaluationResult(BaseModel):
    """Online bandit evaluation summary across episodes."""

    policy_name: str
    episodes: int
    mean_episode_profit: float
    mean_episode_revenue: float
    mean_step_reward: float
    constraint_violation_rate: float


class LinUCBBanditPolicy:
    """Disjoint linear upper confidence bound contextual bandit for discrete price arms."""

    name = "linucb_bandit"

    def __init__(
        self,
        *,
        multipliers: tuple[float, ...] = DEFAULT_PRICE_MULTIPLIERS,
        context_dim: int = 8,
        alpha: float = 0.8,
        l2_reg: float = 1.0,
        epsilon_floor: float = 0.05,
        seed: int = 42,
    ) -> None:
        self.multipliers = multipliers
        self.n_arms = len(multipliers)
        self.context_dim = context_dim
        self.alpha = alpha
        self.epsilon_floor = epsilon_floor
        self._rng = np.random.default_rng(seed)
        self._a = [np.eye(context_dim, dtype=float) * l2_reg for _ in range(self.n_arms)]
        self._b = [np.zeros(context_dim, dtype=float) for _ in range(self.n_arms)]

    def select_arm(
        self,
        obs: np.ndarray,
        *,
        explore: bool = True,
    ) -> tuple[int, float]:
        """Choose arm index and return behavior propensity for off-policy evaluation."""
        x = np.asarray(obs, dtype=float).reshape(-1)
        scores = np.zeros(self.n_arms, dtype=float)
        for arm in range(self.n_arms):
            a_inv = np.linalg.inv(self._a[arm])
            theta = a_inv @ self._b[arm]
            uncertainty = float(np.sqrt(max(0.0, float(x @ a_inv @ x))))
            scores[arm] = float(x @ theta) + self.alpha * uncertainty

        greedy_arm = int(np.argmax(scores))
        if not explore:
            return greedy_arm, 1.0

        probs = np.full(self.n_arms, self.epsilon_floor / self.n_arms, dtype=float)
        probs[greedy_arm] += 1.0 - self.epsilon_floor
        chosen = int(self._rng.choice(self.n_arms, p=probs))
        return chosen, float(probs[chosen])

    def update(self, obs: np.ndarray, arm: int, reward: float) -> None:
        """Update ridge posterior for the chosen arm using normalized reward."""
        x = np.asarray(obs, dtype=float).reshape(-1)
        scaled_reward = float(reward) / 1000.0
        self._a[arm] += np.outer(x, x)
        self._b[arm] += scaled_reward * x

    def select_price(self, obs: np.ndarray, env: ConstrainedPricingEnv) -> float:
        arm, _ = self.select_arm(obs, explore=False)
        return float(env.market_env.config.reference_price * self.multipliers[arm])


class LinearThompsonSamplingPolicy:
    """Contextual Linear Thompson Sampling bandit with Gaussian posterior draws."""

    name = "thompson_sampling_bandit"

    def __init__(
        self,
        *,
        multipliers: tuple[float, ...] = DEFAULT_PRICE_MULTIPLIERS,
        context_dim: int = 8,
        v_scale: float = 0.25,
        l2_reg: float = 1.0,
        epsilon_floor: float = 0.05,
        seed: int = 42,
    ) -> None:
        self.multipliers = multipliers
        self.n_arms = len(multipliers)
        self.context_dim = context_dim
        self.v_scale = v_scale
        self.epsilon_floor = epsilon_floor
        self._rng = np.random.default_rng(seed)
        self._a = [np.eye(context_dim, dtype=float) * l2_reg for _ in range(self.n_arms)]
        self._b = [np.zeros(context_dim, dtype=float) for _ in range(self.n_arms)]

    def select_arm(
        self,
        obs: np.ndarray,
        *,
        explore: bool = True,
    ) -> tuple[int, float]:
        x = np.asarray(obs, dtype=float).reshape(-1)
        sampled_vals = np.zeros(self.n_arms, dtype=float)
        for arm in range(self.n_arms):
            a_inv = np.linalg.inv(self._a[arm])
            mu = a_inv @ self._b[arm]
            if explore:
                cov = (self.v_scale**2) * a_inv
                theta = self._rng.multivariate_normal(mu, cov)
            else:
                theta = mu
            sampled_vals[arm] = float(x @ theta)

        best_arm = int(np.argmax(sampled_vals))
        if not explore:
            return best_arm, 1.0
        probs = np.full(self.n_arms, self.epsilon_floor / self.n_arms, dtype=float)
        probs[best_arm] += 1.0 - self.epsilon_floor
        chosen = int(self._rng.choice(self.n_arms, p=probs))
        return chosen, float(probs[chosen])

    def update(self, obs: np.ndarray, arm: int, reward: float) -> None:
        x = np.asarray(obs, dtype=float).reshape(-1)
        scaled_reward = float(reward) / 1000.0
        self._a[arm] += np.outer(x, x)
        self._b[arm] += scaled_reward * x


def evaluate_bandit_online(
    env: ConstrainedPricingEnv,
    bandit: LinUCBBanditPolicy | LinearThompsonSamplingPolicy,
    *,
    n_episodes: int = 4,
    seed: int = 42,
) -> BanditEvaluationResult:
    """Train and evaluate a contextual bandit online inside `ConstrainedPricingEnv`."""
    ep_profits: list[float] = []
    ep_revs: list[float] = []
    step_rewards: list[float] = []
    total_steps = 0
    total_violations = 0

    for ep in range(n_episodes):
        obs, _ = env.reset(seed=seed + ep)
        ep_profit = 0.0
        ep_rev = 0.0
        done = False
        while not done:
            arm, _ = bandit.select_arm(obs, explore=True)
            target_price = env.market_env.config.reference_price * bandit.multipliers[arm]
            action = env.market_env.price_to_action(target_price)
            next_obs, reward, terminated, truncated, info = env.step(action)
            bandit.update(obs, arm, reward)
            ep_profit += float(info["profit"])
            ep_rev += float(info["revenue"])
            step_rewards.append(float(reward))
            total_steps += 1
            if info.get("constraint_violated"):
                total_violations += 1
            obs = next_obs
            done = terminated or truncated
        ep_profits.append(ep_profit)
        ep_revs.append(ep_rev)

    return BanditEvaluationResult(
        policy_name=bandit.name,
        episodes=n_episodes,
        mean_episode_profit=round(float(np.mean(ep_profits)), 2),
        mean_episode_revenue=round(float(np.mean(ep_revs)), 2),
        mean_step_reward=round(float(np.mean(step_rewards)), 2),
        constraint_violation_rate=round(total_violations / max(1, total_steps), 4),
    )
