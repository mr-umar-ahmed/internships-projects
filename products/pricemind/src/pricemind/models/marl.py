"""Multi-agent RL (MARL) competing sellers to study price wars and tacit collusion risk."""

from __future__ import annotations

import numpy as np
from pydantic import BaseModel


class MARLDuopolyReport(BaseModel):
    """Diagnostics comparing emergent duopoly pricing vs Bertrand-Nash and Monopoly."""

    rounds: int
    nash_price: float
    monopoly_price: float
    mean_market_price: float
    seller_a_total_profit: float
    seller_b_total_profit: float
    price_war_rate: float
    collusion_risk_index: float
    tacit_collusion_flagged: bool


def _duopoly_demand(
    p_a: float,
    p_b: float,
    *,
    market_size: float = 100.0,
    sensitivity: float = 0.035,
    outside_price: float = 160.0,
) -> tuple[float, float]:
    exp_a = float(np.exp(-sensitivity * p_a))
    exp_b = float(np.exp(-sensitivity * p_b))
    exp_0 = float(np.exp(-sensitivity * outside_price))
    denom = exp_a + exp_b + exp_0
    return market_size * (exp_a / denom), market_size * (exp_b / denom)


def _compute_nash_and_monopoly_prices(
    price_grid: np.ndarray,
    base_cost: float,
) -> tuple[float, float]:
    best_joint_profit = -1.0
    monopoly_p = float(price_grid[0])
    for p in price_grid:
        da, db = _duopoly_demand(float(p), float(p))
        joint = (float(p) - base_cost) * (da + db)
        if joint > best_joint_profit:
            best_joint_profit = joint
            monopoly_p = float(p)

    # Symmetric pure/best-response fixed point for Bertrand-Nash on the discrete grid
    nash_p = float(price_grid[0])
    cur = float(price_grid[len(price_grid) // 2])
    for _ in range(15):
        best_p = cur
        best_pi = -1e9
        for cand in price_grid:
            da, _ = _duopoly_demand(float(cand), cur)
            pi = (float(cand) - base_cost) * da
            if pi > best_pi:
                best_pi = pi
                best_p = float(cand)
        if np.isclose(best_p, cur):
            nash_p = best_p
            break
        cur = best_p
        nash_p = best_p

    return round(nash_p, 2), round(monopoly_p, 2)


def simulate_competing_sellers(
    *,
    base_cost: float = 60.0,
    n_rounds: int = 400,
    lr: float = 0.15,
    gamma: float = 0.90,
    seed: int = 42,
) -> MARLDuopolyReport:
    """Simulate two Q-learning sellers in a repeated duopoly and measure price-war/collusion risk."""
    rng = np.random.default_rng(seed)
    price_grid = np.array([70.0, 85.0, 100.0, 115.0, 130.0, 145.0], dtype=float)
    n_actions = len(price_grid)
    nash_p, monopoly_p = _compute_nash_and_monopoly_prices(price_grid, base_cost)

    # State = opponent's previous price index
    q_a = np.zeros((n_actions, n_actions), dtype=float)
    q_b = np.zeros((n_actions, n_actions), dtype=float)
    s_a, s_b = 2, 2

    profits_a: list[float] = []
    profits_b: list[float] = []
    market_prices: list[float] = []
    price_wars = 0

    for t in range(n_rounds):
        eps = max(0.05, 0.40 * (1.0 - t / max(1, n_rounds)))
        a_act = int(rng.integers(n_actions)) if rng.random() < eps else int(np.argmax(q_a[s_a]))
        b_act = int(rng.integers(n_actions)) if rng.random() < eps else int(np.argmax(q_b[s_b]))

        p_a = float(price_grid[a_act])
        p_b = float(price_grid[b_act])
        d_a, d_b = _duopoly_demand(p_a, p_b)
        r_a = (p_a - base_cost) * d_a
        r_b = (p_b - base_cost) * d_b

        next_s_a = b_act
        next_s_b = a_act
        q_a[s_a, a_act] += lr * (r_a + gamma * float(np.max(q_a[next_s_a])) - q_a[s_a, a_act])
        q_b[s_b, b_act] += lr * (r_b + gamma * float(np.max(q_b[next_s_b])) - q_b[s_b, b_act])
        s_a, s_b = next_s_a, next_s_b

        # Evaluate tail equilibrium behavior in second half of horizon
        if t >= n_rounds // 2:
            profits_a.append(r_a)
            profits_b.append(r_b)
            market_prices.extend([p_a, p_b])
            if a_act == 0 and b_act == 0:
                price_wars += 1

    mean_p = float(np.mean(market_prices))
    denom = max(1e-6, monopoly_p - nash_p)
    collusion_idx = float(np.clip((mean_p - nash_p) / denom, -1.0, 2.0))
    eval_rounds = max(1, n_rounds - n_rounds // 2)

    return MARLDuopolyReport(
        rounds=n_rounds,
        nash_price=nash_p,
        monopoly_price=monopoly_p,
        mean_market_price=round(mean_p, 2),
        seller_a_total_profit=round(float(np.sum(profits_a)), 2),
        seller_b_total_profit=round(float(np.sum(profits_b)), 2),
        price_war_rate=round(price_wars / eval_rounds, 4),
        collusion_risk_index=round(collusion_idx, 4),
        tacit_collusion_flagged=collusion_idx > 0.5,
    )
