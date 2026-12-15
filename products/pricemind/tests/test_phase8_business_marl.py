"""Tests for Phase 8 PriceMind business engine: guardrails, A/B CUPED, shadow, MARL, ethics."""

from __future__ import annotations

from datetime import UTC, datetime

import numpy as np
import pandas as pd
import pytest

from platform_core.data_contracts import ContractValidationError, PricingContextEvent
from pricemind.business import (
    GuardrailConfig,
    PriceApprovalQueue,
    PriceGuardrailEngine,
    ShadowModeRunner,
    apply_cuped,
    calculate_sample_size_per_arm,
    compute_expiry_markdown_price,
    evaluate_ab_experiment,
)
from pricemind.fairness import (
    audit_pricing_proxy_fairness,
    detect_competitor_price_anomaly,
    explain_price_decision,
)
from pricemind.models import simulate_competing_sellers


def _sample_event() -> PricingContextEvent:
    return PricingContextEvent(
        event_id="evt-100",
        timestamp=datetime.now(UTC),
        sku_id="SKU-55",
        category="electronics",
        base_cost=500.0,
        mrp_cap=1000.0,
        current_price=800.0,
        competitor_price=830.0,
        inventory_on_hand=15,
        days_to_expiry=5,
        seasonality_tag="diwali_peak",
    )


def test_guardrails_mrp_margin_cooldown_and_expiry_markdown() -> None:
    engine = PriceGuardrailEngine(
        GuardrailConfig(
            min_margin_pct=0.10,
            max_daily_change_pct=0.15,
            human_approval_threshold_pct=0.10,
            cooldown_hours=12.0,
        )
    )
    evt = _sample_event()

    # Cooldown lock holds current_price
    cd_res = engine.evaluate(evt, 910.0, hours_since_last_change=3.0)
    assert cd_res.final_price == 800.0
    assert "cooldown_hold" in cd_res.triggered_rules

    # Huge upward request triggers max_daily_increase + human_approval_required
    hi_res = engine.evaluate(evt, 1500.0, hours_since_last_change=24.0)
    assert hi_res.final_price == 920.0
    assert hi_res.requires_human_approval is True
    assert "mrp_cap" in hi_res.triggered_rules

    # Below-cost request is floored cleanly above margin/brand/daily limits
    lo_res = engine.evaluate(evt, 300.0, hours_since_last_change=24.0)
    assert lo_res.final_price >= 680.0
    assert "margin_floor" in lo_res.triggered_rules

    # Expiry markdown reduces price safely without breaching cost floor
    md_price = compute_expiry_markdown_price(
        base_price=800.0,
        base_cost=500.0,
        mrp_cap=1000.0,
        days_to_expiry=2,
        inventory_on_hand=200,
    )
    assert 510.0 <= md_price < 800.0


def test_ab_power_cuped_and_sequential_guardrail_autostop() -> None:
    n_needed = calculate_sample_size_per_arm(mde_abs=5.0, std_dev=25.0, alpha=0.05, power=0.80)
    assert 350 <= n_needed <= 450

    rng = np.random.default_rng(42)
    n = 400
    x_pre = rng.normal(100.0, 20.0, size=n)
    treatment = rng.integers(0, 2, size=n)
    y_post = 0.85 * x_pre + 6.0 * treatment + rng.normal(0.0, 5.0, size=n)

    _, cuped = apply_cuped(y_post, x_pre, treatment)
    assert cuped.cuped_variance < cuped.raw_variance
    assert cuped.variance_reduction_pct > 50.0

    ship_res = evaluate_ab_experiment(
        y_post=y_post,
        x_pre=x_pre,
        treatment=treatment,
        target_n_per_arm=200,
    )
    assert ship_res.decision == "SHIP_TREATMENT"
    assert ship_res.guardrail_breached is False

    # Guardrail breach on cart abandonment must trigger immediate STOP_GUARDRAIL_BREACH
    abandonment = np.where(treatment == 1, 0.25, 0.10)
    stop_res = evaluate_ab_experiment(
        y_post=y_post,
        x_pre=x_pre,
        treatment=treatment,
        target_n_per_arm=200,
        abandonment_rates=abandonment,
        max_abandonment_lift=0.05,
    )
    assert stop_res.guardrail_breached is True
    assert stop_res.decision == "STOP_GUARDRAIL_BREACH"


def test_shadow_mode_and_human_approval_queue() -> None:
    evt = _sample_event()
    engine = PriceGuardrailEngine()
    shadow = ShadowModeRunner(engine)

    active_p, log_entry = shadow.evaluate_shadow(
        event=evt,
        champion_price=800.0,
        shadow_candidate_price=915.0,
    )
    assert active_p == 800.0
    assert log_entry.shadow_safe_price == 915.0
    assert len(shadow.logs) == 1

    queue = PriceApprovalQueue()
    decision = engine.evaluate(evt, 915.0)
    item = queue.submit_if_needed("prop-1", evt, decision)
    assert item is not None
    assert len(queue.list_pending()) == 1

    approved = queue.approve("prop-1", reviewer="pricing-mgr", reason="Diwali margin ok")
    assert approved.status == "approved"
    assert len(queue.list_pending()) == 0

    item2 = queue.submit_if_needed("prop-2", evt, decision)
    assert item2 is not None
    rejected = queue.reject("prop-2", reviewer="pricing-mgr", reason="Too steep")
    assert rejected.status == "rejected"


def test_anomaly_detector_policy_explainer_and_proxy_fairness() -> None:
    hist = [810.0, 820.0, 815.0, 825.0, 818.0, 822.0]
    ok_rep = detect_competitor_price_anomaly(828.0, hist, mrp_cap=1000.0)
    assert ok_rep.is_anomaly is False
    assert ok_rep.safe_price == 828.0

    bad_spike = detect_competitor_price_anomaly(9999.0, hist, mrp_cap=1000.0)
    assert bad_spike.is_anomaly is True
    assert bad_spike.safe_price == pytest.approx(819.0, abs=1.0)

    mad_outlier = detect_competitor_price_anomaly(150.0, hist, mrp_cap=1000.0)
    assert mad_outlier.is_anomaly is True

    evt = _sample_event()
    dec = PriceGuardrailEngine().evaluate(evt, 900.0)
    exp = explain_price_decision(evt, dec)
    assert exp.new_price == 900.0
    assert "seasonality_lift" in exp.driver_contributions

    audit_df = pd.DataFrame(
        [
            {"region_bucket": "tier1", "quoted_price": 800.0},
            {"region_bucket": "tier2", "quoted_price": 804.0},
        ]
    )
    fair_rep = audit_pricing_proxy_fairness(
        audit_df,
        feature_columns=["competitor_price", "inventory_on_hand"],
        price_col="quoted_price",
        proxy_col="region_bucket",
    )
    assert fair_rep.passes_parity is True

    with pytest.raises(ContractValidationError, match="pincode"):
        audit_pricing_proxy_fairness(
            audit_df,
            feature_columns=["competitor_price", "pincode"],
            price_col="quoted_price",
            proxy_col="region_bucket",
        )


def test_marl_duopoly_diagnostics() -> None:
    report = simulate_competing_sellers(base_cost=60.0, n_rounds=300, seed=42)
    assert report.nash_price <= report.monopoly_price
    assert 0.0 <= report.price_war_rate <= 1.0
    assert report.seller_a_total_profit > 0.0
    assert report.seller_b_total_profit > 0.0
