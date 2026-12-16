"""A/B testing module: power calculator, CUPED variance reduction, sequential testing, auto-stop."""

from __future__ import annotations

import math
from typing import Literal

import numpy as np
from pydantic import BaseModel
from scipy.stats import norm


class CUPEDResult(BaseModel):
    """Outcome of CUPED covariate adjustment comparing raw vs adjusted estimator variance."""

    theta: float
    raw_variance: float
    cuped_variance: float
    variance_reduction_pct: float
    treatment_lift: float
    p_value: float


class SequentialABResult(BaseModel):
    """Sequential A/B experiment outcome with O'Brien-Fleming boundary and guardrail checks."""

    n_control: int
    n_treatment: int
    information_fraction: float
    raw_lift: float
    cuped_lift: float
    variance_reduction_pct: float
    z_statistic: float
    sequential_z_boundary: float
    p_value: float
    guardrail_breached: bool
    guardrail_reasons: list[str]
    decision: Literal["CONTINUE", "SHIP_TREATMENT", "STOP_NO_EFFECT", "STOP_GUARDRAIL_BREACH"]


def calculate_sample_size_per_arm(
    *,
    mde_abs: float,
    std_dev: float,
    alpha: float = 0.05,
    power: float = 0.80,
) -> int:
    """Calculate required observations per arm for a two-sided two-sample z-test."""
    if mde_abs <= 0 or std_dev <= 0:
        raise ValueError("mde_abs and std_dev must be strictly positive")
    if not (0.0 < alpha < 0.5) or not (0.5 <= power < 1.0):
        raise ValueError("alpha must be in (0, 0.5) and power in [0.5, 1.0)")
    z_alpha = float(norm.ppf(1.0 - alpha / 2.0))
    z_beta = float(norm.ppf(power))
    n_per_arm = 2.0 * ((z_alpha + z_beta) ** 2) * (std_dev**2) / (mde_abs**2)
    return int(math.ceil(n_per_arm))


def apply_cuped(
    y_post: np.ndarray,
    x_pre: np.ndarray,
    treatment: np.ndarray,
) -> tuple[np.ndarray, CUPEDResult]:
    """Apply CUPED variance reduction: Y_cuped = Y_post - theta * (X_pre - mean(X_pre))."""
    y = np.asarray(y_post, dtype=float).reshape(-1)
    x = np.asarray(x_pre, dtype=float).reshape(-1)
    t = np.asarray(treatment, dtype=int).reshape(-1)
    if not (len(y) == len(x) == len(t)) or len(y) < 4:
        raise ValueError("y_post, x_pre, and treatment must match in length (>= 4)")

    var_x = float(np.var(x, ddof=1))
    theta = float(np.cov(y, x, ddof=1)[0, 1] / var_x) if var_x > 1e-12 else 0.0
    y_cuped = y - theta * (x - float(np.mean(x)))

    raw_var = float(np.var(y, ddof=1))
    cuped_var = float(np.var(y_cuped, ddof=1))
    reduction_pct = (1.0 - cuped_var / max(1e-12, raw_var)) * 100.0

    ctrl = y_cuped[t == 0]
    trt = y_cuped[t == 1]
    if len(ctrl) < 2 or len(trt) < 2:
        raise ValueError("Both control and treatment arms must have >= 2 observations")

    lift = float(np.mean(trt) - np.mean(ctrl))
    se = float(np.sqrt(np.var(ctrl, ddof=1) / len(ctrl) + np.var(trt, ddof=1) / len(trt)))
    z_stat = lift / max(1e-12, se)
    p_val = float(2.0 * (1.0 - norm.cdf(abs(z_stat))))

    return y_cuped, CUPEDResult(
        theta=round(theta, 6),
        raw_variance=round(raw_var, 4),
        cuped_variance=round(cuped_var, 4),
        variance_reduction_pct=round(reduction_pct, 2),
        treatment_lift=round(lift, 4),
        p_value=round(p_val, 6),
    )


def evaluate_ab_experiment(
    *,
    y_post: np.ndarray,
    x_pre: np.ndarray,
    treatment: np.ndarray,
    target_n_per_arm: int,
    abandonment_rates: np.ndarray | None = None,
    max_abandonment_lift: float = 0.05,
    alpha: float = 0.05,
) -> SequentialABResult:
    """Evaluate a sequential A/B experiment using CUPED and guardrail auto-stop rules."""
    y = np.asarray(y_post, dtype=float).reshape(-1)
    t = np.asarray(treatment, dtype=int).reshape(-1)
    n_ctrl = int((t == 0).sum())
    n_trt = int((t == 1).sum())
    info_frac = float(np.clip(min(n_ctrl, n_trt) / max(1, target_n_per_arm), 0.05, 1.0))

    y_cuped, cuped_res = apply_cuped(y, x_pre, t)
    raw_lift = float(np.mean(y[t == 1]) - np.mean(y[t == 0]))

    ctrl = y_cuped[t == 0]
    trt = y_cuped[t == 1]
    se = float(np.sqrt(np.var(ctrl, ddof=1) / len(ctrl) + np.var(trt, ddof=1) / len(trt)))
    z_stat = float((np.mean(trt) - np.mean(ctrl)) / max(1e-12, se))

    # O'Brien-Fleming sequential spending boundary scales as z_{alpha/2} / sqrt(t)
    z_alpha = float(norm.ppf(1.0 - alpha / 2.0))
    seq_boundary = z_alpha / math.sqrt(info_frac)

    guardrail_reasons: list[str] = []
    if abandonment_rates is not None:
        ab = np.asarray(abandonment_rates, dtype=float).reshape(-1)
        ab_delta = float(np.mean(ab[t == 1]) - np.mean(ab[t == 0]))
        if ab_delta > max_abandonment_lift:
            guardrail_reasons.append(
                f"Cart abandonment increased by {ab_delta:.3f} (> {max_abandonment_lift:.3f})"
            )

    breached = len(guardrail_reasons) > 0
    if breached:
        decision: Literal[
            "CONTINUE", "SHIP_TREATMENT", "STOP_NO_EFFECT", "STOP_GUARDRAIL_BREACH"
        ] = "STOP_GUARDRAIL_BREACH"
    elif abs(z_stat) >= seq_boundary:
        decision = "SHIP_TREATMENT" if z_stat > 0 else "STOP_NO_EFFECT"
    elif info_frac >= 1.0:
        decision = "STOP_NO_EFFECT"
    else:
        decision = "CONTINUE"

    return SequentialABResult(
        n_control=n_ctrl,
        n_treatment=n_trt,
        information_fraction=round(info_frac, 4),
        raw_lift=round(raw_lift, 4),
        cuped_lift=cuped_res.treatment_lift,
        variance_reduction_pct=cuped_res.variance_reduction_pct,
        z_statistic=round(z_stat, 4),
        sequential_z_boundary=round(seq_boundary, 4),
        p_value=cuped_res.p_value,
        guardrail_breached=breached,
        guardrail_reasons=guardrail_reasons,
        decision=decision,
    )
