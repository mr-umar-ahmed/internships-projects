"""Shadow mode runner and human-in-the-loop price approval workflow."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field

from platform_core.data_contracts import PricingContextEvent
from pricemind.business.guardrails import GuardrailDecision, PriceGuardrailEngine


class ShadowComparisonLog(BaseModel):
    """Silent log comparing champion production price vs shadow candidate policy."""

    event_id: str
    sku_id: str
    champion_price: float
    shadow_raw_price: float
    shadow_safe_price: float
    price_delta_pct: float
    shadow_triggered_rules: list[str]
    logged_at_utc: datetime = Field(default_factory=lambda: datetime.now(UTC))


class PriceApprovalItem(BaseModel):
    """Human-in-the-loop approval record for large price moves."""

    proposal_id: str
    sku_id: str
    current_price: float
    proposed_price: float
    pct_change: float
    status: Literal["pending", "approved", "rejected"] = "pending"
    reviewer: str | None = None
    reason: str | None = None
    updated_at_utc: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ShadowModeRunner:
    """Runs a candidate policy silently beside the active champion without customer impact."""

    def __init__(self, guardrails: PriceGuardrailEngine | None = None) -> None:
        self.guardrails = guardrails or PriceGuardrailEngine()
        self.logs: list[ShadowComparisonLog] = []

    def evaluate_shadow(
        self,
        *,
        event: PricingContextEvent,
        champion_price: float,
        shadow_candidate_price: float,
    ) -> tuple[float, ShadowComparisonLog]:
        """Return active `champion_price` untouched while logging `shadow_safe_price`."""
        decision: GuardrailDecision = self.guardrails.evaluate(event, shadow_candidate_price)
        delta_pct = ((decision.final_price - champion_price) / max(1e-6, champion_price)) * 100.0
        entry = ShadowComparisonLog(
            event_id=event.event_id,
            sku_id=event.sku_id,
            champion_price=round(champion_price, 2),
            shadow_raw_price=round(shadow_candidate_price, 2),
            shadow_safe_price=decision.final_price,
            price_delta_pct=round(delta_pct, 2),
            shadow_triggered_rules=decision.triggered_rules,
        )
        self.logs.append(entry)
        return champion_price, entry


class PriceApprovalQueue:
    """In-memory human override & approval workflow for large price adjustments."""

    def __init__(self) -> None:
        self._items: dict[str, PriceApprovalItem] = {}

    def submit_if_needed(
        self,
        proposal_id: str,
        event: PricingContextEvent,
        decision: GuardrailDecision,
    ) -> PriceApprovalItem | None:
        """Enqueue a proposal only when `requires_human_approval` is True."""
        if not decision.requires_human_approval:
            return None
        pct_change = (
            (decision.final_price - event.current_price) / max(1e-6, event.current_price)
        ) * 100.0
        item = PriceApprovalItem(
            proposal_id=proposal_id,
            sku_id=event.sku_id,
            current_price=event.current_price,
            proposed_price=decision.final_price,
            pct_change=round(pct_change, 2),
        )
        self._items[proposal_id] = item
        return item

    def approve(
        self, proposal_id: str, *, reviewer: str, reason: str = "approved"
    ) -> PriceApprovalItem:
        item = self._items[proposal_id]
        updated = item.model_copy(
            update={
                "status": "approved",
                "reviewer": reviewer,
                "reason": reason,
                "updated_at_utc": datetime.now(UTC),
            }
        )
        self._items[proposal_id] = updated
        return updated

    def reject(self, proposal_id: str, *, reviewer: str, reason: str) -> PriceApprovalItem:
        item = self._items[proposal_id]
        updated = item.model_copy(
            update={
                "status": "rejected",
                "reviewer": reviewer,
                "reason": reason,
                "updated_at_utc": datetime.now(UTC),
            }
        )
        self._items[proposal_id] = updated
        return updated

    def list_pending(self) -> list[PriceApprovalItem]:
        return [item for item in self._items.values() if item.status == "pending"]
