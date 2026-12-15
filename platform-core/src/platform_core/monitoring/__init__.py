"""Evidently drift detection, feature staleness, and degradation monitoring."""

from platform_core.monitoring.drift import (
    DriftReportResult,
    StalenessCheckResult,
    check_feature_staleness,
    evaluate_data_drift,
)

__all__ = [
    "DriftReportResult",
    "StalenessCheckResult",
    "check_feature_staleness",
    "evaluate_data_drift",
]
