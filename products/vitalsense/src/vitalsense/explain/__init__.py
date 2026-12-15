"""VitalSense clinical explanation exports."""

from vitalsense.explain.nlg import (
    CitationCheckResult,
    ClinicianExplanation,
    ExplanationContext,
    PatientExplanation,
    collect_allowed_numbers,
    explain_prediction,
    try_ollama_patient_summary,
    validate_explanation_citations,
)

__all__ = [
    "CitationCheckResult",
    "ClinicianExplanation",
    "ExplanationContext",
    "PatientExplanation",
    "collect_allowed_numbers",
    "explain_prediction",
    "try_ollama_patient_summary",
    "validate_explanation_citations",
]
