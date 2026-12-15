"""Off-Policy Evaluation (IPS, SNIPS, Doubly Robust) with 95% bootstrap confidence intervals."""

from __future__ import annotations

import numpy as np
from pydantic import BaseModel
from sklearn.linear_model import Ridge

from pricemind.models.offline_rl import LoggedTransitionBatch


class OPEEstimate(BaseModel):
    """Off-policy value estimate with bootstrap confidence interval and effective sample size."""

    estimator: str
    policy_name: str
    mean_step_value: float
    ci_low_95: float
    ci_high_95: float
    effective_sample_size: float
    n_samples: int


def _fit_reward_model(
    states: np.ndarray,
    actions: np.ndarray,
    rewards: np.ndarray,
    n_arms: int,
) -> Ridge:
    one_hot = np.eye(n_arms, dtype=float)[actions]
    x = np.hstack([states, one_hot])
    return Ridge(alpha=1.0).fit(x, rewards)


def _predict_all_arm_rewards(
    model: Ridge,
    states: np.ndarray,
    n_arms: int,
) -> np.ndarray:
    n = states.shape[0]
    preds = np.zeros((n, n_arms), dtype=float)
    for arm in range(n_arms):
        one_hot = np.zeros((n, n_arms), dtype=float)
        one_hot[:, arm] = 1.0
        preds[:, arm] = model.predict(np.hstack([states, one_hot]))
    return preds


def _bootstrap_ci(
    values: np.ndarray,
    *,
    weights: np.ndarray | None = None,
    self_normalize: bool = False,
    n_bootstrap: int = 300,
    seed: int = 42,
) -> tuple[float, float, float]:
    rng = np.random.default_rng(seed)
    n = len(values)
    if self_normalize and weights is not None:
        point = float(np.sum(values) / max(1e-8, float(np.sum(weights))))
    else:
        point = float(np.mean(values))

    boot_means = np.empty(n_bootstrap, dtype=float)
    for b in range(n_bootstrap):
        idx = rng.integers(0, n, size=n)
        if self_normalize and weights is not None:
            boot_means[b] = float(np.sum(values[idx]) / max(1e-8, float(np.sum(weights[idx]))))
        else:
            boot_means[b] = float(np.mean(values[idx]))
    lo, hi = np.percentile(boot_means, [2.5, 97.5])
    return round(point, 2), round(float(lo), 2), round(float(hi), 2)


def evaluate_policy_off_policy(
    batch: LoggedTransitionBatch,
    target_action_probs: np.ndarray,
    *,
    policy_name: str,
    weight_clip: float = 10.0,
    n_bootstrap: int = 300,
    seed: int = 42,
) -> list[OPEEstimate]:
    """Estimate target policy step value using IPS, SNIPS, and Doubly Robust with 95% CIs."""
    n, n_arms = target_action_probs.shape
    if n == 0 or len(batch.states) != n:
        raise ValueError("target_action_probs rows must match non-empty batch size")

    idx_rows = np.arange(n)
    pi_taken = np.asarray(target_action_probs[idx_rows, batch.actions], dtype=float)
    mu_taken = np.clip(np.asarray(batch.propensities, dtype=float), 1e-4, 1.0)
    raw_w = pi_taken / mu_taken
    w = np.clip(raw_w, 0.0, weight_clip)

    ess = round(float((np.sum(w) ** 2) / max(1e-8, float(np.sum(w**2)))), 2)
    r = np.asarray(batch.rewards, dtype=float)

    # 1. IPS
    ips_terms = w * r
    ips_pt, ips_lo, ips_hi = _bootstrap_ci(ips_terms, n_bootstrap=n_bootstrap, seed=seed)

    # 2. Self-Normalized IPS (SNIPS)
    snips_pt, snips_lo, snips_hi = _bootstrap_ci(
        ips_terms, weights=w, self_normalize=True, n_bootstrap=n_bootstrap, seed=seed + 1
    )

    # 3. Doubly Robust (DR) with cross-fitted linear reward baseline
    split = max(1, n // 2)
    model_a = _fit_reward_model(batch.states[:split], batch.actions[:split], r[:split], n_arms)
    model_b = _fit_reward_model(batch.states[split:], batch.actions[split:], r[split:], n_arms)
    q_hat = np.vstack(
        [
            _predict_all_arm_rewards(model_b, batch.states[:split], n_arms),
            _predict_all_arm_rewards(model_a, batch.states[split:], n_arms),
        ]
    )
    v_hat = np.sum(target_action_probs * q_hat, axis=1)
    q_taken = q_hat[idx_rows, batch.actions]
    dr_terms = v_hat + w * (r - q_taken)
    dr_pt, dr_lo, dr_hi = _bootstrap_ci(dr_terms, n_bootstrap=n_bootstrap, seed=seed + 2)

    return [
        OPEEstimate(
            estimator="IPS",
            policy_name=policy_name,
            mean_step_value=ips_pt,
            ci_low_95=ips_lo,
            ci_high_95=ips_hi,
            effective_sample_size=ess,
            n_samples=n,
        ),
        OPEEstimate(
            estimator="SNIPS",
            policy_name=policy_name,
            mean_step_value=snips_pt,
            ci_low_95=snips_lo,
            ci_high_95=snips_hi,
            effective_sample_size=ess,
            n_samples=n,
        ),
        OPEEstimate(
            estimator="DoublyRobust",
            policy_name=policy_name,
            mean_step_value=dr_pt,
            ci_low_95=dr_lo,
            ci_high_95=dr_hi,
            effective_sample_size=ess,
            n_samples=n,
        ),
    ]
