"""Bridge module: Diagnostic lab demand pricing (strictly independent of patient health/urgency)."""

from lab_demand_pricing.api import build_lab_pricing_router
from lab_demand_pricing.pricing import (
    LabDemandPricingEngine,
    LabSlotQuote,
    SlotAllocationPlan,
    generate_synthetic_lab_slots,
)

HARD_ETHICS_POLICY: str = (
    "Lab demand pricing may use slot utilization, bundle composition, and reagent expiry ONLY. "
    "Patient health status, diagnosis, risk score, and clinical urgency are strictly prohibited."
)

__all__ = [
    "HARD_ETHICS_POLICY",
    "LabDemandPricingEngine",
    "LabSlotQuote",
    "SlotAllocationPlan",
    "build_lab_pricing_router",
    "generate_synthetic_lab_slots",
]
