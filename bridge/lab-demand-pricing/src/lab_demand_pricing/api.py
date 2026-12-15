"""FastAPI router exposing patient-agnostic lab slot pricing for LIMS / MedX integration."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from lab_demand_pricing.pricing import LabDemandPricingEngine, LabSlotQuote
from platform_core.data_contracts import LabSlotPricingRequest
from platform_core.serving import AuthConfig, Role, TokenPayload, make_role_dependency


def build_lab_pricing_router(
    *,
    auth_config: AuthConfig,
) -> APIRouter:
    """Create RBAC-protected lab slot pricing router (seller/analyst/admin roles)."""
    router = APIRouter(prefix="/api/v1/lab-pricing", tags=["lab-demand-pricing"])
    engine = LabDemandPricingEngine()
    allowed: Any = make_role_dependency(auth_config, Role.SELLER, Role.ANALYST, Role.ADMIN)

    @router.post("/quote", response_model=LabSlotQuote)
    def quote_lab_slot(
        req: LabSlotPricingRequest,
        _: TokenPayload = Depends(allowed),  # noqa: B008
    ) -> LabSlotQuote:
        return engine.quote_slot(req)

    return router
