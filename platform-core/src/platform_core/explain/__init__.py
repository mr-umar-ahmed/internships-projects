"""Explainability, counterfactuals, faithfulness, and calibration utilities."""

from platform_core.explain.attributions import (
    FeatureAttribution,
    GlobalImportance,
    LocalExplanation,
    compute_integrated_gradients,
    compute_lime_explanation,
    compute_shap_explanations,
)
from platform_core.explain.calibration import (
    CalibrationMetrics,
    ProbabilityCalibrator,
    compute_calibration_metrics,
)
from platform_core.explain.counterfactuals import (
    CounterfactualChange,
    CounterfactualResult,
    generate_actionable_counterfactuals,
)
from platform_core.explain.faithfulness import (
    FaithfulnessReport,
    compute_faithfulness_curves,
)

__all__ = [
    "CalibrationMetrics",
    "CounterfactualChange",
    "CounterfactualResult",
    "FaithfulnessReport",
    "FeatureAttribution",
    "GlobalImportance",
    "LocalExplanation",
    "ProbabilityCalibrator",
    "compute_calibration_metrics",
    "compute_faithfulness_curves",
    "compute_integrated_gradients",
    "compute_lime_explanation",
    "compute_shap_explanations",
    "generate_actionable_counterfactuals",
]
