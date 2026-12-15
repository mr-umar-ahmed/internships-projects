"""Offline RL policies (CQL and IQL) trained purely from logged market trajectories."""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F  # noqa: N812

from platform_core.training import set_global_seed
from pricemind.simulator.constrained_env import (
    DEFAULT_PRICE_MULTIPLIERS,
    ConstrainedPricingEnv,
)


@dataclass(frozen=True)
class LoggedTransitionBatch:
    """Offline RL dataset collected by a behavior policy with known propensities."""

    states: np.ndarray
    actions: np.ndarray
    rewards: np.ndarray
    next_states: np.ndarray
    dones: np.ndarray
    propensities: np.ndarray


def collect_logged_offline_dataset(
    env: ConstrainedPricingEnv,
    *,
    n_episodes: int = 8,
    multipliers: tuple[float, ...] = DEFAULT_PRICE_MULTIPLIERS,
    seed: int = 42,
) -> LoggedTransitionBatch:
    """Collect logged trajectories using a stochastic behavior policy with exact propensities."""
    rng = np.random.default_rng(seed)
    n_arms = len(multipliers)
    # Mildly informed stochastic behavior policy favoring middle arms (for realistic OPE support)
    base_probs = np.array([0.08, 0.14, 0.18, 0.22, 0.18, 0.12, 0.08], dtype=float)
    if len(base_probs) != n_arms:
        base_probs = np.full(n_arms, 1.0 / n_arms, dtype=float)
    base_probs = base_probs / base_probs.sum()

    states, actions, rewards, next_states, dones, propensities = [], [], [], [], [], []
    for ep in range(n_episodes):
        obs, _ = env.reset(seed=seed + ep)
        done = False
        while not done:
            arm = int(rng.choice(n_arms, p=base_probs))
            prop = float(base_probs[arm])
            target_price = env.market_env.config.reference_price * multipliers[arm]
            act = env.market_env.price_to_action(target_price)
            next_obs, reward, terminated, truncated, _ = env.step(act)
            done_flag = bool(terminated or truncated)

            states.append(obs.copy())
            actions.append(arm)
            rewards.append(float(reward))
            next_states.append(next_obs.copy())
            dones.append(float(done_flag))
            propensities.append(prop)

            obs = next_obs
            done = done_flag

    return LoggedTransitionBatch(
        states=np.asarray(states, dtype=np.float32),
        actions=np.asarray(actions, dtype=np.int64),
        rewards=np.asarray(rewards, dtype=np.float32),
        next_states=np.asarray(next_states, dtype=np.float32),
        dones=np.asarray(dones, dtype=np.float32),
        propensities=np.asarray(propensities, dtype=np.float32),
    )


class _QNetwork(nn.Module):
    def __init__(self, state_dim: int, n_actions: int, hidden_dim: int = 64) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.GELU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.GELU(),
            nn.Linear(hidden_dim, n_actions),
        )

    def forward(self, s: torch.Tensor) -> torch.Tensor:
        return cast(torch.Tensor, self.net(s))


class CQLPricingPolicy:
    """Discrete Conservative Q-Learning (CQL) trained purely offline."""

    name = "offline_cql"

    def __init__(
        self,
        *,
        state_dim: int = 8,
        multipliers: tuple[float, ...] = DEFAULT_PRICE_MULTIPLIERS,
        cql_alpha: float = 0.5,
        gamma: float = 0.95,
        seed: int = 42,
    ) -> None:
        set_global_seed(seed)
        self.multipliers = multipliers
        self.n_arms = len(multipliers)
        self.cql_alpha = cql_alpha
        self.gamma = gamma
        self.q_net = _QNetwork(state_dim, self.n_arms)
        self.target_q = _QNetwork(state_dim, self.n_arms)
        self.target_q.load_state_dict(self.q_net.state_dict())

    def fit_offline(
        self,
        batch: LoggedTransitionBatch,
        *,
        epochs: int = 60,
        lr: float = 3e-3,
    ) -> CQLPricingPolicy:
        """Optimize TD error + CQL conservative log-sum-exp regularizer on static data."""
        optimizer = torch.optim.AdamW(self.q_net.parameters(), lr=lr, weight_decay=1e-4)
        s = torch.tensor(batch.states, dtype=torch.float32)
        a = torch.tensor(batch.actions, dtype=torch.long)
        r = torch.tensor(batch.rewards / 1000.0, dtype=torch.float32)
        ns = torch.tensor(batch.next_states, dtype=torch.float32)
        d = torch.tensor(batch.dones, dtype=torch.float32)

        self.q_net.train()
        for step in range(epochs):
            q_all = self.q_net(s)
            q_taken = q_all.gather(1, a.unsqueeze(1)).squeeze(1)

            with torch.no_grad():
                next_q_max = self.target_q(ns).max(dim=1).values
                td_target = r + self.gamma * (1.0 - d) * next_q_max

            td_loss = F.smooth_l1_loss(q_taken, td_target)
            cql_penalty = (torch.logsumexp(q_all, dim=1) - q_taken).mean()
            loss = td_loss + self.cql_alpha * cql_penalty

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

            if (step + 1) % 10 == 0:
                self.target_q.load_state_dict(self.q_net.state_dict())

        self.q_net.eval()
        return self

    def action_probabilities(self, states: np.ndarray, *, temperature: float = 0.25) -> np.ndarray:
        """Return smoothed evaluation policy probabilities `(N, n_arms)` for OPE."""
        self.q_net.eval()
        with torch.no_grad():
            q_vals = self.q_net(torch.tensor(states, dtype=torch.float32))
            probs = torch.softmax(q_vals / max(1e-3, temperature), dim=-1)
        return probs.cpu().numpy()

    def select_price(self, obs: np.ndarray, env: ConstrainedPricingEnv) -> float:
        self.q_net.eval()
        with torch.no_grad():
            q_vals = self.q_net(torch.tensor(obs, dtype=torch.float32).unsqueeze(0))
            arm = int(torch.argmax(q_vals, dim=-1).item())
        return float(env.market_env.config.reference_price * self.multipliers[arm])


class IQLPricingPolicy:
    """Implicit Q-Learning (IQL) avoiding OOD action queries via expectile value learning."""

    name = "offline_iql"

    def __init__(
        self,
        *,
        state_dim: int = 8,
        multipliers: tuple[float, ...] = DEFAULT_PRICE_MULTIPLIERS,
        expectile_tau: float = 0.7,
        beta: float = 2.0,
        gamma: float = 0.95,
        seed: int = 42,
    ) -> None:
        set_global_seed(seed)
        self.multipliers = multipliers
        self.n_arms = len(multipliers)
        self.tau = expectile_tau
        self.beta = beta
        self.gamma = gamma
        self.q_net = _QNetwork(state_dim, self.n_arms)
        self.v_net = nn.Sequential(
            nn.Linear(state_dim, 64),
            nn.GELU(),
            nn.Linear(64, 1),
        )
        self.actor = _QNetwork(state_dim, self.n_arms)

    def fit_offline(
        self,
        batch: LoggedTransitionBatch,
        *,
        epochs: int = 60,
        lr: float = 3e-3,
    ) -> IQLPricingPolicy:
        """Fit V(s) expectile, Q(s, a) TD backup, and advantage-weighted actor offline."""
        opt_v = torch.optim.AdamW(self.v_net.parameters(), lr=lr)
        opt_q = torch.optim.AdamW(self.q_net.parameters(), lr=lr)
        opt_pi = torch.optim.AdamW(self.actor.parameters(), lr=lr)

        s = torch.tensor(batch.states, dtype=torch.float32)
        a = torch.tensor(batch.actions, dtype=torch.long)
        r = torch.tensor(batch.rewards / 1000.0, dtype=torch.float32)
        ns = torch.tensor(batch.next_states, dtype=torch.float32)
        d = torch.tensor(batch.dones, dtype=torch.float32)

        for _ in range(epochs):
            with torch.no_grad():
                q_sa_target = self.q_net(s).gather(1, a.unsqueeze(1)).squeeze(1)
            v_s = self.v_net(s).squeeze(-1)
            diff = q_sa_target - v_s
            weight = torch.where(diff > 0, self.tau, 1.0 - self.tau)
            v_loss = (weight * (diff**2)).mean()
            opt_v.zero_grad()
            v_loss.backward()
            opt_v.step()

            with torch.no_grad():
                v_next = self.v_net(ns).squeeze(-1)
                q_backup = r + self.gamma * (1.0 - d) * v_next
            q_sa = self.q_net(s).gather(1, a.unsqueeze(1)).squeeze(1)
            q_loss = F.mse_loss(q_sa, q_backup)
            opt_q.zero_grad()
            q_loss.backward()
            opt_q.step()

            with torch.no_grad():
                adv = torch.clamp(q_sa - self.v_net(s).squeeze(-1), min=-5.0, max=5.0)
                exp_adv = torch.clamp(torch.exp(self.beta * adv), max=20.0)
            logits = self.actor(s)
            log_probs = F.log_softmax(logits, dim=-1).gather(1, a.unsqueeze(1)).squeeze(1)
            pi_loss = -(exp_adv * log_probs).mean()
            opt_pi.zero_grad()
            pi_loss.backward()
            opt_pi.step()

        self.actor.eval()
        return self

    def action_probabilities(self, states: np.ndarray) -> np.ndarray:
        """Return actor action probabilities `(N, n_arms)` for OPE."""
        self.actor.eval()
        with torch.no_grad():
            logits = self.actor(torch.tensor(states, dtype=torch.float32))
            probs = torch.softmax(logits, dim=-1)
        return probs.cpu().numpy()

    def select_price(self, obs: np.ndarray, env: ConstrainedPricingEnv) -> float:
        self.actor.eval()
        with torch.no_grad():
            logits = self.actor(torch.tensor(obs, dtype=torch.float32).unsqueeze(0))
            arm = int(torch.argmax(logits, dim=-1).item())
        return float(env.market_env.config.reference_price * self.multipliers[arm])
