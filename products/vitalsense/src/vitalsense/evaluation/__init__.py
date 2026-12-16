"""Evaluation splits, subgroup audits, Fairlearn mitigation, and red-team suites."""

from vitalsense.evaluation.fairness import (
    FairlearnAuditReport,
    FairlearnMitigationReport,
    audit_fairlearn_classifier,
    mitigate_equalized_odds,
)
from vitalsense.evaluation.redteam import (
    RedTeamCaseResult,
    RedTeamSuiteReport,
    run_vitalsense_redteam_suite,
)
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
    "FairlearnAuditReport",
    "FairlearnMitigationReport",
    "RedTeamCaseResult",
    "RedTeamSuiteReport",
    "SplitIndices",
    "SubgroupAuditReport",
    "SubgroupMetrics",
    "add_age_bands",
    "audit_fairlearn_classifier",
    "evaluate_subgroups",
    "external_cohort_split",
    "mitigate_equalized_odds",
    "patient_level_split",
    "run_vitalsense_redteam_suite",
    "temporal_split",
]
