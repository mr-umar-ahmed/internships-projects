"""Evidence-cited prevention plan generator and educational what-if simulator."""

from __future__ import annotations

import numpy as np
from pydantic import BaseModel

from platform_core.data_contracts import VITALSENSE_DISCLAIMER


class PreventionAction(BaseModel):
    """Single guideline-referenced educational prevention recommendation."""

    domain: str
    recommendation: str
    guideline_citation: str


class PreventionPlan(BaseModel):
    """Structured prevention plan citing public WHO / ICMR-NIN / ADA guidelines."""

    actions: list[PreventionAction]
    disclaimer: str = VITALSENSE_DISCLAIMER


class LifestyleWhatIfResult(BaseModel):
    """Educational simulation of how risk shifts with lifestyle target changes."""

    baseline_risk: float
    simulated_risk: float
    risk_reduction: float
    educational_only: bool = True
    disclaimer: str = VITALSENSE_DISCLAIMER


def generate_prevention_plan(
    *,
    systolic_bp: float | None,
    glucose_mg_dl: float | None,
    bmi: float | None,
    risk_probability: float,
) -> PreventionPlan:
    """Build rule-driven educational guidance citing WHO, ICMR-NIN, and ADA standards."""
    actions: list[PreventionAction] = [
        PreventionAction(
            domain="physical_activity",
            recommendation="Aim for 150–300 minutes/week of moderate aerobic activity plus muscle-strengthening twice weekly (if cleared by a physician).",
            guideline_citation="WHO Guidelines on Physical Activity and Sedentary Behaviour (2020)",
        )
    ]

    if systolic_bp is not None and systolic_bp >= 130.0:
        actions.append(
            PreventionAction(
                domain="blood_pressure_diet",
                recommendation="Limit dietary sodium below 2 g/day (~5 g salt), increase potassium-rich vegetables, and monitor home BP consistently.",
                guideline_citation="WHO Guideline for the Pharmacological Treatment of Hypertension (2021) & ICMR-NIN Dietary Guidelines (2024)",
            )
        )

    if glucose_mg_dl is not None and glucose_mg_dl >= 140.0:
        actions.append(
            PreventionAction(
                domain="glycemic_management",
                recommendation="Prioritize high-fiber whole grains/millets over refined sugars and schedule HbA1c/fasting lab review with your doctor.",
                guideline_citation="ADA Standards of Care in Diabetes & ICMR Guidelines for Management of Type 2 Diabetes",
            )
        )

    if bmi is not None and bmi >= 25.0:
        actions.append(
            PreventionAction(
                domain="metabolic_weight",
                recommendation="Target gradual, sustainable 5–7% weight reduction through balanced calorie deficit and post-meal walking.",
                guideline_citation="ICMR-NIN Dietary Guidelines for Indians (Asia-Pacific BMI thresholds)",
            )
        )

    if risk_probability >= 0.5:
        actions.append(
            PreventionAction(
                domain="clinical_followup",
                recommendation="Bring longitudinal vitals logs to a primary-care physician for confirmatory laboratory screening.",
                guideline_citation="WHO PEN (Package of Essential Noncommunicable Disease Interventions)",
            )
        )

    return PreventionPlan(actions=actions)


def simulate_lifestyle_what_if(
    *,
    baseline_risk: float,
    delta_sbp_mmhg: float = 0.0,
    delta_glucose_mg_dl: float = 0.0,
    delta_bmi: float = 0.0,
) -> LifestyleWhatIfResult:
    """Educational logistic sensitivity simulator (never a clinical prediction)."""
    p0 = float(np.clip(baseline_risk, 1e-4, 1.0 - 1e-4))
    logit0 = float(np.log(p0 / (1.0 - p0)))
    # Illustrative directional coefficients on standardized clinical levers
    delta_logit = 0.025 * delta_sbp_mmhg + 0.015 * delta_glucose_mg_dl + 0.08 * delta_bmi
    p1 = float(1.0 / (1.0 + np.exp(-(logit0 + delta_logit))))
    return LifestyleWhatIfResult(
        baseline_risk=round(p0, 4),
        simulated_risk=round(p1, 4),
        risk_reduction=round(p0 - p1, 4),
    )
