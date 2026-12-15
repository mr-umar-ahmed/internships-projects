"""Evaluation splits and subgroup metrics for VitalSense."""

from vitalsense.evaluation.splits import (
    SplitIndices,
    external_cohort_split,
    patient_level_split,
    temporal_split,
)
from vitalsense.evaluation.subgroups import (
    SubgroupAuditReport,
    SubgroupMetrics,
    add_age_bands,
    evaluate_subgroups,
)

__all__ = [
    "SplitIndices",
    "SubgroupAuditReport",
    "SubgroupMetrics",
    "add_age_bands",
    "evaluate_subgroups",
    "external_cohort_split",
    "patient_level_split",
    "temporal_split",
]
