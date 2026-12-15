"""Tests for VitalSense dual-view clinical NLG and hallucination citation guardrails."""

from __future__ import annotations

from types import SimpleNamespace

import httpx
import pytest

from platform_core.explain import (
    CounterfactualChange,
    CounterfactualResult,
    FeatureAttribution,
    LocalExplanation,
)
from vitalsense.explain import (
    ExplanationContext,
    explain_prediction,
    validate_explanation_citations,
)


def _sample_context(*, defer: bool = False) -> ExplanationContext:
    return ExplanationContext(
        task_name="diabetes",
        calibrated_probability=0.72,
        uncertainty_std=0.14 if defer else 0.04,
        defer_to_clinician=defer,
        local_explanation=LocalExplanation(
            method="shap",
            base_value=0.30,
            predicted_value=0.72,
            attributions=[
                FeatureAttribution(feature="glucose", value=185.0, attribution=0.28),
                FeatureAttribution(feature="bmi", value=33.5, attribution=0.11),
                FeatureAttribution(feature="age", value=54.0, attribution=0.05),
            ],
        ),
        counterfactuals=[
            CounterfactualResult(
                original_probability=0.72,
                counterfactual_probability=0.38,
                risk_reduction=0.34,
                changes=[
                    CounterfactualChange(
                        feature="glucose",
                        original_value=185.0,
                        counterfactual_value=125.0,
                        delta=-60.0,
                    )
                ],
                immutable_respected=True,
                method="dice_random",
            )
        ],
    )


def test_patient_and_clinician_templates_verify_citations() -> None:
    ctx = _sample_context(defer=True)
    patient_exp, clinician_exp = explain_prediction(ctx, use_ollama=False)

    assert patient_exp.citations_verified is True
    assert clinician_exp.citations_verified is True
    assert "NOT A MEDICAL DEVICE" in patient_exp.disclaimer
    assert "qualified doctor" in patient_exp.summary
    assert "DEFER TO CLINICIAN" in clinician_exp.narrative
    assert "185.0->125.0" in clinician_exp.counterfactual_summary


def test_citation_guardrail_rejects_hallucinated_numbers(monkeypatch: pytest.MonkeyPatch) -> None:
    ctx = _sample_context(defer=False)

    good = validate_explanation_citations(
        "Your diabetes risk is 72.0% driven by glucose 185.0.",
        ctx,
    )
    assert good.valid is True

    bad = validate_explanation_citations(
        "Your diabetes risk is 99.4% and lowering glucose to 80.0 cures it.",
        ctx,
    )
    assert bad.valid is False
    assert 99.4 in bad.unverified_numbers

    # Mock Ollama returning a hallucinated number -> guardrail must block and fall back
    def fake_ollama_hallucination(*args: object, **kwargs: object) -> SimpleNamespace:
        return SimpleNamespace(
            json=lambda: {"response": "Risk is 91.5% and you need 500 mg pills."},
            raise_for_status=lambda: None,
        )

    monkeypatch.setattr(httpx, "post", fake_ollama_hallucination)
    patient_exp, _ = explain_prediction(ctx, use_ollama=True)
    assert patient_exp.source == "rule_template_guardrail_fallback"
    assert patient_exp.citations_verified is True

    # Mock Ollama returning strictly grounded numbers -> accepted
    def fake_ollama_grounded(*args: object, **kwargs: object) -> SimpleNamespace:
        return SimpleNamespace(
            json=lambda: {"response": "Estimated screening risk is 72.0% (uncertainty 0.04)."},
            raise_for_status=lambda: None,
        )

    monkeypatch.setattr(httpx, "post", fake_ollama_grounded)
    patient_ok, _ = explain_prediction(ctx, use_ollama=True)
    assert patient_ok.source == "ollama:llama3.2"
    assert patient_ok.citations_verified is True
