"""FastAPI router for PriceMind quotes, guardrails, shadow mode, approvals, and A/B eval."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, sessionmaker

from platform_core.data_contracts import PriceRecommendation, PricingContextEvent
from platform_core.serving import AuthConfig, Role, TokenPayload, make_role_dependency
from platform_core.serving.db import AuditLogEntry, PricingApprovalRecord, ShadowLogRecord
from pricemind.business import (
    PriceGuardrailEngine,
    compute_expiry_markdown_price,
    evaluate_ab_experiment,
)
from pricemind.fairness import detect_competitor_price_anomaly, explain_price_decision


class QuoteRequest(BaseModel):
    """PriceMind interactive quote request with optional competitor feed history."""

    event: PricingContextEvent
    competitor_history: list[float] = Field(default_factory=list)
    hours_since_last_change: float = Field(default=24.0, ge=0.0)
    shadow_candidate_price: float | None = Field(default=None, gt=0.0)


class ApprovalDecisionRequest(BaseModel):
    """Approve or reject a flagged large price change."""

    decision: Literal["approved", "rejected"]
    reason: str = Field(default="Reviewed by pricing manager", max_length=500)


class ABExperimentRequest(BaseModel):
    """Run sequential CUPED evaluation over experiment observations."""

    y_post: list[float]
    x_pre: list[float]
    treatment: list[int]
    target_n_per_arm: int = Field(ge=10)
    abandonment_rates: list[float] | None = None
    max_abandonment_lift: float = Field(default=0.05, gt=0.0)


def _propose_candidate_price(event: PricingContextEvent, safe_comp_price: float | None) -> float:
    base = event.current_price
    if event.seasonality_tag == "diwali_peak":
        base *= 1.12
    elif event.seasonality_tag == "weekend":
        base *= 1.05
    elif event.seasonality_tag == "clearance":
        base *= 0.88

    if safe_comp_price is not None:
        base = 0.65 * base + 0.35 * safe_comp_price
    if event.inventory_on_hand < 15:
        base *= 1.06

    if event.days_to_expiry is not None and event.days_to_expiry <= 14:
        return compute_expiry_markdown_price(
            base_price=base,
            base_cost=event.base_cost,
            mrp_cap=event.mrp_cap,
            days_to_expiry=event.days_to_expiry,
            inventory_on_hand=event.inventory_on_hand,
        )
    return round(base, 2)


def build_pricemind_router(
    *,
    auth_config: AuthConfig,
    session_factory: sessionmaker[Session],
) -> APIRouter:
    """Create RBAC-protected PriceMind API router backed by SQLAlchemy."""
    router = APIRouter(prefix="/api/v1/pricemind", tags=["pricemind"])
    seller_roles: Any = make_role_dependency(auth_config, Role.SELLER, Role.ANALYST, Role.ADMIN)
    engine = PriceGuardrailEngine()

    @router.post("/quote")
    def generate_quote(
        req: QuoteRequest,
        claims: TokenPayload = Depends(seller_roles),  # noqa: B008
    ) -> dict[str, Any]:
        evt = req.event
        safe_comp = evt.competitor_price
        anomaly_report = None
        if evt.competitor_price is not None:
            anomaly_report = detect_competitor_price_anomaly(
                evt.competitor_price,
                req.competitor_history,
                mrp_cap=evt.mrp_cap,
            )
            safe_comp = anomaly_report.safe_price
            evt = evt.model_copy(update={"competitor_price": safe_comp})

        raw_candidate = _propose_candidate_price(evt, safe_comp)
        decision = engine.evaluate(
            evt,
            raw_candidate,
            hours_since_last_change=req.hours_since_last_change,
        )
        explanation = explain_price_decision(evt, decision)

        rec = PriceRecommendation(
            sku_id=evt.sku_id,
            recommended_price=decision.final_price,
            lower_bound=decision.lower_bound,
            upper_bound=decision.upper_bound,
            policy_name="pricemind_constrained_policy_v1",
            explanation_drivers=explanation.driver_contributions,
            requires_human_approval=decision.requires_human_approval,
        )

        # Build elasticity curve points around current quote for Seller UI chart
        price_grid = np.linspace(decision.lower_bound, decision.upper_bound, 9)
        elasticity_curve = [
            {
                "price": round(float(p), 2),
                "expected_demand": round(18.0 * (evt.current_price / max(1.0, float(p))) ** 1.6, 2),
                "expected_profit": round(
                    (float(p) - evt.base_cost)
                    * (18.0 * (evt.current_price / max(1.0, float(p))) ** 1.6),
                    2,
                ),
            }
            for p in price_grid
        ]

        with session_factory() as db:
            if decision.requires_human_approval:
                proposal_id = f"prop-{evt.event_id}"
                existing = db.get(PricingApprovalRecord, proposal_id)
                if existing is None:
                    db.add(
                        PricingApprovalRecord(
                            proposal_id=proposal_id,
                            sku_id=evt.sku_id,
                            current_price=evt.current_price,
                            proposed_price=decision.final_price,
                            pct_change=explanation.pct_change,
                            status="pending",
                        )
                    )

            if req.shadow_candidate_price is not None:
                shadow_dec = engine.evaluate(evt, req.shadow_candidate_price)
                delta_pct = (
                    (shadow_dec.final_price - decision.final_price)
                    / max(1e-6, decision.final_price)
                ) * 100.0
                db.add(
                    ShadowLogRecord(
                        event_id=evt.event_id,
                        sku_id=evt.sku_id,
                        champion_price=decision.final_price,
                        shadow_safe_price=shadow_dec.final_price,
                        price_delta_pct=round(delta_pct, 2),
                        triggered_rules=",".join(shadow_dec.triggered_rules),
                    )
                )

            db.add(
                AuditLogEntry(
                    actor_id=claims.sub,
                    actor_role=claims.role.value,
                    product="pricemind",
                    action="quote",
                    resource_id=evt.sku_id,
                    details=f"final_price={decision.final_price};approval={decision.requires_human_approval}",
                )
            )
            db.commit()

        return {
            "recommendation": rec.model_dump(),
            "guardrails": decision.model_dump(),
            "explanation": explanation.model_dump(),
            "competitor_anomaly": anomaly_report.model_dump() if anomaly_report else None,
            "elasticity_curve": elasticity_curve,
        }

    @router.get("/approvals")
    def list_approvals(
        _: TokenPayload = Depends(seller_roles),  # noqa: B008
    ) -> dict[str, Any]:
        with session_factory() as db:
            rows = db.scalars(
                select(PricingApprovalRecord)
                .order_by(desc(PricingApprovalRecord.updated_at))
                .limit(30)
            ).all()
        return {
            "approvals": [
                {
                    "proposal_id": r.proposal_id,
                    "sku_id": r.sku_id,
                    "current_price": r.current_price,
                    "proposed_price": r.proposed_price,
                    "pct_change": r.pct_change,
                    "status": r.status,
                    "reviewer": r.reviewer,
                    "reason": r.reason,
                    "updated_at": r.updated_at.isoformat(),
                }
                for r in rows
            ]
        }

    @router.post("/approvals/{proposal_id}/decide")
    def decide_approval(
        proposal_id: str,
        payload: ApprovalDecisionRequest,
        claims: TokenPayload = Depends(seller_roles),  # noqa: B008
    ) -> dict[str, Any]:
        with session_factory() as db:
            row = db.get(PricingApprovalRecord, proposal_id)
            if row is None:
                raise HTTPException(status_code=404, detail="Proposal not found")
            row.status = payload.decision
            row.reviewer = claims.sub
            row.reason = payload.reason
            row.updated_at = datetime.now(UTC)
            db.add(
                AuditLogEntry(
                    actor_id=claims.sub,
                    actor_role=claims.role.value,
                    product="pricemind",
                    action=f"approval_{payload.decision}",
                    resource_id=proposal_id,
                    details=payload.reason,
                )
            )
            db.commit()
            return {
                "proposal_id": row.proposal_id,
                "status": row.status,
                "reviewer": row.reviewer,
                "reason": row.reason,
            }

    @router.get("/shadow-logs")
    def list_shadow_logs(
        _: TokenPayload = Depends(seller_roles),  # noqa: B008
    ) -> dict[str, Any]:
        with session_factory() as db:
            rows = db.scalars(
                select(ShadowLogRecord).order_by(desc(ShadowLogRecord.id)).limit(30)
            ).all()
        return {
            "shadow_logs": [
                {
                    "id": r.id,
                    "event_id": r.event_id,
                    "sku_id": r.sku_id,
                    "champion_price": r.champion_price,
                    "shadow_safe_price": r.shadow_safe_price,
                    "price_delta_pct": r.price_delta_pct,
                    "triggered_rules": r.triggered_rules,
                    "logged_at": r.logged_at.isoformat(),
                }
                for r in rows
            ]
        }

    @router.post("/experiments/evaluate")
    def run_ab_evaluation(
        payload: ABExperimentRequest,
        _: TokenPayload = Depends(seller_roles),  # noqa: B008
    ) -> dict[str, Any]:
        res = evaluate_ab_experiment(
            y_post=np.asarray(payload.y_post, dtype=float),
            x_pre=np.asarray(payload.x_pre, dtype=float),
            treatment=np.asarray(payload.treatment, dtype=int),
            target_n_per_arm=payload.target_n_per_arm,
            abandonment_rates=(
                np.asarray(payload.abandonment_rates, dtype=float)
                if payload.abandonment_rates is not None
                else None
            ),
            max_abandonment_lift=payload.max_abandonment_lift,
        )
        return res.model_dump()

    return router
