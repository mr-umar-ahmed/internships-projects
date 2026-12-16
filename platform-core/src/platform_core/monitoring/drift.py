"""Evidently drift, feature staleness, and automatic model degradation monitoring."""

from __future__ import annotations

from datetime import UTC, datetime

import evidently
import pandas as pd
from evidently.presets import DataDriftPreset
from pydantic import BaseModel


class DriftReportResult(BaseModel):
    """Structured drift detection summary triggering automatic degraded banners."""

    model_name: str
    evaluated_at_utc: str
    total_columns: int
    drifted_columns_count: int
    drifted_columns: list[str]
    drift_share: float
    degraded_share_threshold: float
    is_degraded: bool
    banner_message: str | None
    column_scores: dict[str, float]


class StalenessCheckResult(BaseModel):
    """Feature freshness check result against serving SLA."""

    feature_view: str
    age_seconds: float
    max_staleness_seconds: float
    is_stale: bool
    status_note: str


def evaluate_data_drift(
    model_name: str,
    reference_df: pd.DataFrame,
    current_df: pd.DataFrame,
    *,
    degraded_share_threshold: float = 0.35,
    pvalue_threshold: float = 0.05,
) -> DriftReportResult:
    """Run Evidently DataDriftPreset and return degradation status + banner."""
    if reference_df.empty or current_df.empty:
        raise ValueError("reference_df and current_df must both be non-empty")

    common_cols = [c for c in reference_df.columns if c in current_df.columns]
    if not common_cols:
        raise ValueError("reference_df and current_df share no overlapping columns")

    ref_sub = reference_df[common_cols].copy()
    cur_sub = current_df[common_cols].copy()
    report = evidently.Report([DataDriftPreset()])
    snapshot = report.run(cur_sub, ref_sub).dict()

    drifted_cols: list[str] = []
    col_scores: dict[str, float] = {}
    drift_share = 0.0
    drifted_count = 0

    for metric in snapshot.get("metrics", []):
        cfg = metric.get("config", {})
        mtype = str(cfg.get("type", ""))
        val = metric.get("value")
        if "DriftedColumnsCount" in mtype and isinstance(val, dict):
            drifted_count = int(round(float(val.get("count", 0.0))))
            drift_share = float(val.get("share", 0.0))
        elif "ValueDrift" in mtype and "column" in cfg and val is not None:
            col = str(cfg["column"])
            score = float(val)
            col_scores[col] = round(score, 6)
            method = str(cfg.get("method", ""))
            thresh = float(cfg.get("threshold", pvalue_threshold))
            is_col_drifted = score < thresh if "p_value" in method.lower() else score > thresh
            if is_col_drifted:
                drifted_cols.append(col)

    is_degraded = drift_share >= degraded_share_threshold
    banner = (
        f"MODEL DEGRADED ({model_name}): {drifted_count}/{len(common_cols)} features drifted "
        f"(share={drift_share:.2%}). Automatic fallback / rollback recommended."
        if is_degraded
        else None
    )
    return DriftReportResult(
        model_name=model_name,
        evaluated_at_utc=datetime.now(UTC).isoformat(),
        total_columns=len(common_cols),
        drifted_columns_count=drifted_count,
        drifted_columns=sorted(set(drifted_cols)),
        drift_share=round(drift_share, 4),
        degraded_share_threshold=degraded_share_threshold,
        is_degraded=is_degraded,
        banner_message=banner,
        column_scores=col_scores,
    )


def check_feature_staleness(
    feature_view: str,
    last_updated_utc: datetime,
    *,
    now_utc: datetime | None = None,
    max_staleness_seconds: float = 3600.0,
) -> StalenessCheckResult:
    """Verify online/offline features do not exceed the serving freshness SLA."""
    now_ts = now_utc or datetime.now(UTC)
    ref_ts = (
        last_updated_utc.replace(tzinfo=UTC)
        if last_updated_utc.tzinfo is None
        else last_updated_utc.astimezone(UTC)
    )
    age_s = max(0.0, (now_ts - ref_ts).total_seconds())
    stale = age_s > max_staleness_seconds
    note = (
        f"Feature view '{feature_view}' is STALE ({age_s:.1f}s > {max_staleness_seconds:.1f}s SLA)."
        if stale
        else f"Feature view '{feature_view}' is fresh ({age_s:.1f}s <= {max_staleness_seconds:.1f}s SLA)."
    )
    return StalenessCheckResult(
        feature_view=feature_view,
        age_seconds=round(age_s, 2),
        max_staleness_seconds=max_staleness_seconds,
        is_stale=stale,
        status_note=note,
    )
