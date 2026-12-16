"""Dual-audience (patient vs clinician) explanation generator with citation guardrails."""

from __future__ import annotations

import re

import httpx
from pydantic import BaseModel, Field

from platform_core.data_contracts import VITALSENSE_DISCLAIMER
from platform_core.explain import (
    CounterfactualResult,
    FeatureAttribution,
    LocalExplanation,
)

_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])(-?\d+(?:\.\d+)?)")


class ExplanationContext(BaseModel):
    """Verified model, attribution, and counterfactual facts permitted in explanations."""

    task_name: str
    calibrated_probability: float
    uncertainty_std: float
    defer_to_clinician: bool
    local_explanation: LocalExplanation
    counterfactuals: list[CounterfactualResult] = Field(default_factory=list)


class CitationCheckResult(BaseModel):
    """Outcome of checking generated explanation text against verified model outputs."""

    valid: bool
    extracted_numbers: list[float]
    unverified_numbers: list[float]


class PatientExplanation(BaseModel):
    """Plain-language educational explanation for patients."""

    summary: str
    key_drivers: list[str]
    actionable_steps: list[str]
    disclaimer: str = VITALSENSE_DISCLAIMER
    citations_verified: bool
    source: str


class ClinicianExplanation(BaseModel):
    """Technical decision-support explanation for clinicians."""

    task_name: str
    risk_score: float
    uncertainty_std: float
    defer_to_clinician: bool
    top_attributions: list[FeatureAttribution]
    counterfactual_summary: str
    narrative: str
    disclaimer: str = VITALSENSE_DISCLAIMER
    citations_verified: bool
    source: str


def collect_allowed_numbers(context: ExplanationContext) -> list[float]:
    """Enumerate every numeric fact grounded in the model outputs and inputs."""
    allowed = [
        context.calibrated_probability,
        context.calibrated_probability * 100.0,
        round(context.calibrated_probability * 100.0, 1),
        round(context.calibrated_probability * 100.0, 0),
        context.uncertainty_std,
        context.local_explanation.base_value,
        context.local_explanation.predicted_value,
    ]
    for attr in context.local_explanation.attributions:
        allowed.extend([attr.value, attr.attribution])
    for cf in context.counterfactuals:
        allowed.extend(
            [
                cf.original_probability,
                cf.original_probability * 100.0,
                cf.counterfactual_probability,
                cf.counterfactual_probability * 100.0,
                cf.risk_reduction,
                cf.risk_reduction * 100.0,
            ]
        )
        for ch in cf.changes:
            allowed.extend([ch.original_value, ch.counterfactual_value, ch.delta])
    return allowed


def validate_explanation_citations(
    text: str,
    context: ExplanationContext,
    *,
    tolerance: float = 0.15,
) -> CitationCheckResult:
    """Verify every number in `text` appears in `context` model outputs within `tolerance`."""
    allowed = collect_allowed_numbers(context)
    extracted = [float(match) for match in _NUMBER_RE.findall(text)]
    unverified = [
        num for num in extracted if not any(abs(num - ref) <= tolerance for ref in allowed)
    ]
    return CitationCheckResult(
        valid=len(unverified) == 0,
        extracted_numbers=extracted,
        unverified_numbers=unverified,
    )


def _format_patient_template(context: ExplanationContext) -> PatientExplanation:
    pct = round(context.calibrated_probability * 100.0, 1)
    top_attrs = context.local_explanation.attributions[:3]

    if context.defer_to_clinician:
        summary = (
            f"For {context.task_name} screening, the model estimated {pct}% risk "
            f"(uncertainty {round(context.uncertainty_std, 3)}), which is not confident enough "
            "to make an automated call. Please review these measurements with a qualified doctor."
        )
    else:
        summary = (
            f"For {context.task_name} screening, the estimated risk score is {pct}% "
            f"(uncertainty {round(context.uncertainty_std, 3)})."
        )

    drivers = [
        (
            f"{a.feature} (measured {a.value}) "
            f"{'increased' if a.attribution >= 0 else 'reduced'} the estimated risk."
        )
        for a in top_attrs
    ]

    steps: list[str] = []
    if context.counterfactuals:
        cf = context.counterfactuals[0]
        drop_pct = round(cf.risk_reduction * 100.0, 1)
        for ch in cf.changes[:3]:
            steps.append(
                f"In a what-if simulation, adjusting {ch.feature} from {ch.original_value} "
                f"to {ch.counterfactual_value} lowered simulated risk by {drop_pct}%."
            )
    if not steps:
        steps.append("Discuss regular monitoring and healthy lifestyle habits with your clinician.")

    full_text = " ".join([summary, *drivers, *steps])
    citation_check = validate_explanation_citations(full_text, context)
    return PatientExplanation(
        summary=summary,
        key_drivers=drivers,
        actionable_steps=steps,
        citations_verified=citation_check.valid,
        source="rule_template",
    )


def _format_clinician_template(context: ExplanationContext) -> ClinicianExplanation:
    top_attrs = context.local_explanation.attributions[:5]
    attr_parts = [f"{a.feature}={a.value} ({a.attribution:+.3f})" for a in top_attrs]

    cf_summary = "No actionable counterfactual change generated."
    if context.counterfactuals and context.counterfactuals[0].changes:
        cf = context.counterfactuals[0]
        deltas = ", ".join(
            f"{ch.feature}: {ch.original_value}->{ch.counterfactual_value}" for ch in cf.changes[:3]
        )
        cf_summary = (
            f"Actionable counterfactual ({cf.method}): {deltas}; "
            f"prob {round(cf.original_probability, 3)} -> {round(cf.counterfactual_probability, 3)}."
        )

    defer_note = (
        "DEFER TO CLINICIAN (conformal/epistemic threshold triggered)."
        if context.defer_to_clinician
        else "Conformal singleton confident."
    )
    narrative = (
        f"Task={context.task_name} | Calibrated p={round(context.calibrated_probability, 4)} | "
        f"Std={round(context.uncertainty_std, 4)} | {defer_note} "
        f"Top {context.local_explanation.method} drivers: {'; '.join(attr_parts)}. {cf_summary}"
    )
    citation_check = validate_explanation_citations(narrative, context)
    return ClinicianExplanation(
        task_name=context.task_name,
        risk_score=round(context.calibrated_probability, 4),
        uncertainty_std=round(context.uncertainty_std, 4),
        defer_to_clinician=context.defer_to_clinician,
        top_attributions=top_attrs,
        counterfactual_summary=cf_summary,
        narrative=narrative,
        citations_verified=citation_check.valid,
        source="rule_template",
    )


def try_ollama_patient_summary(
    context: ExplanationContext,
    *,
    model_name: str = "llama3.2",
    endpoint: str = "http://localhost:11434/api/generate",
    timeout_s: float = 3.0,
) -> tuple[str | None, bool]:
    """Optionally query local Ollama and accept output ONLY if citation guardrail passes."""
    grounded_facts = _format_patient_template(context)
    prompt = (
        "Rewrite this patient screening summary in plain, supportive language. "
        "STRICT RULE: Only cite numbers that appear verbatim in the source text.\n"
        f"Source: {grounded_facts.summary}"
    )
    try:
        resp = httpx.post(
            endpoint,
            json={"model": model_name, "prompt": prompt, "stream": False},
            timeout=timeout_s,
        )
        resp.raise_for_status()
        candidate = str(resp.json().get("response", "")).strip()
    except Exception:
        return None, False

    if not candidate:
        return None, False
    check = validate_explanation_citations(candidate, context)
    if not check.valid:
        return None, True  # Guardrail blocked hallucinated numeric claim
    return candidate, False


def explain_prediction(
    context: ExplanationContext,
    *,
    use_ollama: bool = False,
    ollama_model: str = "llama3.2",
) -> tuple[PatientExplanation, ClinicianExplanation]:
    """Generate verified patient and clinician explanations with citation guardrails."""
    patient_exp = _format_patient_template(context)
    clinician_exp = _format_clinician_template(context)

    if use_ollama:
        ollama_text, blocked = try_ollama_patient_summary(context, model_name=ollama_model)
        if ollama_text is not None:
            patient_exp = patient_exp.model_copy(
                update={"summary": ollama_text, "source": f"ollama:{ollama_model}"}
            )
        elif blocked:
            patient_exp = patient_exp.model_copy(
                update={"source": "rule_template_guardrail_fallback"}
            )

    return patient_exp, clinician_exp
