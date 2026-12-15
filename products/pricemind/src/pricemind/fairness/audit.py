"""Competitor feed anomaly detection, policy explainer, and proxy fairness audits."""

from __future__ import annotations

import numpy as np
import pandas as pd
from fairlearn.metrics import MetricFrame, demographic_parity_difference, selection_rate
from pydantic import BaseModel, Field

from platform_core.data_contracts import (
    PROHIBITED_PRICING_ATTRIBUTES,
    PricingContextEvent,
    reject_prohibited_columns,
)
from pricemind.business.guardrails import GuardrailDecision


class CompetitorAnomalyReport(BaseModel):
    """Result of screening a scraped competitor price feed for spikes or glitches."""

    candidate_price: float
    is_anomaly: bool
    robust_z_score: float
    safe_price: float
    reason: str


class PricingExplanation(BaseModel):
    """Human-readable attribution explaining why PriceMind moved a SKU price."""

    sku_id: str
    old_price: float
    new_price: float
    pct_change: float
    driver_contributions: dict[str, float] = Field(default_factory=dict)
    summary: str


class ProxyFairnessAuditReport(BaseModel):
    """Post-hoc audit verifying quoted prices do not systematically vary by proxy cohort."""

    proxy_col: str
    group_mean_prices: dict[str, float]
    max_to_min_ratio: float
    max_disparity_pct: float
    passes_parity: bool


def detect_competitor_price_anomaly(
    candidate_price: float,
    historical_prices: list[float] | np.ndarray,
    *,
    mrp_cap: float,
    z_threshold: float = 4.5,
) -> CompetitorAnomalyReport:
    """Detect poisoned/scraped competitor price spikes via bounds + robust MAD z-score."""
    hist = np.asarray(historical_prices, dtype=float).reshape(-1)
    fallback = float(np.median(hist)) if len(hist) > 0 else float(mrp_cap)

    if candidate_price <= 0.0 or candidate_price > 3.0 * mrp_cap:
        return CompetitorAnomalyReport(
            candidate_price=round(candidate_price, 2),
            is_anomaly=True,
            robust_z_score=99.0,
            safe_price=round(fallback, 2),
            reason="Competitor price outside valid (0, 3*MRP] bounds",
        )

    if len(hist) < 4:
        return CompetitorAnomalyReport(
            candidate_price=round(candidate_price, 2),
            is_anomaly=False,
            robust_z_score=0.0,
            safe_price=round(candidate_price, 2),
            reason="Passed bounds check (short history)",
        )

    med = float(np.median(hist))
    mad = float(np.median(np.abs(hist - med)))
    scale = max(1e-3, 1.4826 * mad)
    if mad < 1e-6:
        scale = max(1e-3, 0.05 * med)
    robust_z = abs(candidate_price - med) / scale
    is_anom = robust_z > z_threshold
    return CompetitorAnomalyReport(
        candidate_price=round(candidate_price, 2),
        is_anomaly=is_anom,
        robust_z_score=round(robust_z, 3),
        safe_price=round(fallback if is_anom else candidate_price, 2),
        reason="MAD outlier detected in competitor feed" if is_anom else "Normal competitor quote",
    )


def explain_price_decision(
    event: PricingContextEvent,
    decision: GuardrailDecision,
) -> PricingExplanation:
    """Explain 'why did the price change?' using signed economic and guardrail drivers."""
    old_p = event.current_price
    new_p = decision.final_price
    pct = ((new_p - old_p) / max(1e-6, old_p)) * 100.0
    drivers: dict[str, float] = {}

    if event.competitor_price is not None:
        drivers["competitor_gap"] = round(event.competitor_price - old_p, 2)
    if event.seasonality_tag in {"diwali_peak", "weekend"}:
        drivers["seasonality_lift"] = round(0.10 * old_p, 2)
    elif event.seasonality_tag == "clearance":
        drivers["clearance_markdown"] = round(-0.12 * old_p, 2)
    if event.days_to_expiry is not None and event.days_to_expiry <= 14:
        drivers["expiry_urgency"] = round(-0.15 * old_p, 2)
    if event.inventory_on_hand < 20:
        drivers["low_inventory_scarcity"] = round(0.08 * old_p, 2)
    if decision.was_clamped:
        drivers["guardrail_clamp_adjustment"] = round(decision.final_price - decision.raw_price, 2)

    top_driver = (
        max(drivers.items(), key=lambda kv: abs(kv[1]))[0] if drivers else "baseline_anchor"
    )
    summary = (
        f"Price moved {old_p:.2f} -> {new_p:.2f} ({pct:+.2f}%), "
        f"primarily driven by {top_driver}"
        + (f"; guardrails={decision.triggered_rules}" if decision.triggered_rules else ".")
    )
    return PricingExplanation(
        sku_id=event.sku_id,
        old_price=round(old_p, 2),
        new_price=round(new_p, 2),
        pct_change=round(pct, 2),
        driver_contributions=drivers,
        summary=summary,
    )


def audit_pricing_proxy_fairness(
    audit_df: pd.DataFrame,
    *,
    feature_columns: list[str],
    price_col: str,
    proxy_col: str,
    max_allowed_disparity_pct: float = 2.0,
) -> ProxyFairnessAuditReport:
    """Verify prohibited columns are absent from model features AND quoted prices match parity."""
    reject_prohibited_columns(feature_columns, PROHIBITED_PRICING_ATTRIBUTES, "model_features")
    if proxy_col not in audit_df.columns or price_col not in audit_df.columns:
        raise ValueError(f"audit_df must contain '{price_col}' and '{proxy_col}'")

    means = {
        str(k): round(float(v), 2)
        for k, v in audit_df.groupby(proxy_col, dropna=False)[price_col].mean().items()
    }
    vals = list(means.values())
    lo = max(1e-6, min(vals))
    hi = max(vals)
    ratio = hi / lo
    disparity_pct = (ratio - 1.0) * 100.0
    return ProxyFairnessAuditReport(
        proxy_col=proxy_col,
        group_mean_prices=means,
        max_to_min_ratio=round(ratio, 4),
        max_disparity_pct=round(disparity_pct, 2),
        passes_parity=disparity_pct <= max_allowed_disparity_pct,
    )


class FairlearnPricingParityReport(BaseModel):
    """Fairlearn MetricFrame audit on premium-price assignment rate across proxy cohorts."""

    proxy_col: str
    reference_price: float
    overall_premium_rate: float
    group_premium_rates: dict[str, float]
    demographic_parity_diff: float
    passes_fairlearn_parity: bool


def audit_pricemind_fairlearn_parity(
    audit_df: pd.DataFrame,
    *,
    feature_columns: list[str],
    price_col: str,
    proxy_col: str,
    max_dp_diff: float = 0.05,
) -> FairlearnPricingParityReport:
    """Use Fairlearn MetricFrame to verify high-price rate does not track proxy cohorts."""
    reject_prohibited_columns(feature_columns, PROHIBITED_PRICING_ATTRIBUTES, "model_features")
    if proxy_col not in audit_df.columns or price_col not in audit_df.columns:
        raise ValueError(f"audit_df must contain '{price_col}' and '{proxy_col}'")

    prices = pd.to_numeric(audit_df[price_col], errors="coerce").to_numpy(dtype=float)
    median_price = float(np.nanmedian(prices))
    high_price_flag = (prices > median_price * 1.02).astype(int)
    y_dummy = np.ones_like(high_price_flag)
    sens = audit_df[proxy_col].astype(str).to_numpy()

    frame = MetricFrame(
        metrics={"premium_rate": selection_rate},
        y_true=y_dummy,
        y_pred=high_price_flag,
        sensitive_features=sens,
    )
    dp_diff = float(
        demographic_parity_difference(y_dummy, high_price_flag, sensitive_features=sens)
    )
    group_rates = {str(k): round(float(v), 4) for k, v in frame.by_group["premium_rate"].items()}
    return FairlearnPricingParityReport(
        proxy_col=proxy_col,
        reference_price=round(median_price, 2),
        overall_premium_rate=round(float(frame.overall["premium_rate"]), 4),
        group_premium_rates=group_rates,
        demographic_parity_diff=round(dp_diff, 4),
        passes_fairlearn_parity=dp_diff <= max_dp_diff,
    )
