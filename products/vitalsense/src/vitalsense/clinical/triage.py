"""Sensitivity-first clinical triage engine and longitudinal trend alerts."""

from __future__ import annotations

from typing import Literal

import numpy as np
from pydantic import BaseModel

from platform_core.data_contracts import VITALSENSE_DISCLAIMER, VitalReading

TriageLevel = Literal["routine", "see_doctor_soon", "urgent"]


class TrendAlert(BaseModel):
    """Alert triggered when a physiological channel trends persistently upward/downward."""

    metric: str
    slope_per_reading: float
    direction: Literal["rising", "falling"]
    message: str


class TriageAssessment(BaseModel):
    """Conservative educational triage output prioritizing sensitivity over specificity."""

    level: TriageLevel
    reasons: list[str]
    trend_alerts: list[TrendAlert]
    sensitivity_tradeoff_note: str = (
        "Conservative screening thresholds favor false-positive doctor referrals over missed acute alerts."
    )
    disclaimer: str = VITALSENSE_DISCLAIMER


def detect_longitudinal_trends(readings: list[VitalReading]) -> list[TrendAlert]:
    """Detect rising BP or glucose trajectories across >= 3 chronological readings."""
    if len(readings) < 3:
        return []
    ordered = sorted(readings, key=lambda r: r.recorded_at)
    alerts: list[TrendAlert] = []

    checks = [
        (
            "systolic_bp_mmhg",
            3.0,
            "rising",
            "Persistent rising systolic BP trend over recent readings.",
        ),
        ("glucose_mg_dl", 8.0, "rising", "Persistent rising glucose trend over recent readings."),
    ]
    for field_name, min_slope, direction, msg in checks:
        vals = [getattr(r, field_name) for r in ordered if getattr(r, field_name) is not None]
        if len(vals) < 3:
            continue
        x = np.arange(len(vals), dtype=float)
        y = np.asarray(vals, dtype=float)
        slope = float(np.polyfit(x, y, 1)[0])
        if slope >= min_slope:
            alerts.append(
                TrendAlert(
                    metric=field_name,
                    slope_per_reading=round(slope, 2),
                    direction=direction,  # type: ignore[arg-type]
                    message=msg,
                )
            )
    return alerts


def evaluate_triage(
    *,
    latest_vitals: VitalReading | None,
    risk_probability: float,
    defer_to_clinician: bool,
    history: list[VitalReading] | None = None,
) -> TriageAssessment:
    """Assign conservative routine / see_doctor_soon / urgent triage level."""
    reasons: list[str] = []
    trend_alerts = detect_longitudinal_trends(
        history or ([] if latest_vitals is None else [latest_vitals])
    )

    urgent = False
    soon = False

    if latest_vitals is not None:
        sbp = latest_vitals.systolic_bp_mmhg
        dbp = latest_vitals.diastolic_bp_mmhg
        spo2 = latest_vitals.spo2_pct
        glu = latest_vitals.glucose_mg_dl
        hr = latest_vitals.heart_rate_bpm

        if (sbp is not None and sbp >= 180.0) or (dbp is not None and dbp >= 120.0):
            urgent = True
            reasons.append("Hypertensive-range vital reading (BP >= 180/120 mmHg).")
        elif (sbp is not None and sbp >= 140.0) or (dbp is not None and dbp >= 90.0):
            soon = True
            reasons.append("Elevated blood pressure (>= 140/90 mmHg).")

        if spo2 is not None and spo2 < 90.0:
            urgent = True
            reasons.append("Low oxygen saturation (SpO2 < 90%).")
        elif spo2 is not None and spo2 < 94.0:
            soon = True
            reasons.append("Borderline low oxygen saturation (SpO2 < 94%).")

        if glu is not None and (glu >= 300.0 or glu < 55.0):
            urgent = True
            reasons.append("Critical-range glucose reading (>= 300 or < 55 mg/dL).")
        elif glu is not None and glu >= 180.0:
            soon = True
            reasons.append("Hyperglycemic reading (glucose >= 180 mg/dL).")

        if hr is not None and (hr >= 130.0 or hr <= 40.0):
            urgent = True
            reasons.append("Extreme heart rate reading (>= 130 or <= 40 bpm).")

    if risk_probability >= 0.75:
        soon = True
        reasons.append(f"High model risk estimate ({risk_probability:.2f} >= 0.75).")
    elif risk_probability >= 0.50 or defer_to_clinician:
        soon = True
        reasons.append("Moderate risk or low model confidence — clinician review advised.")

    if trend_alerts:
        soon = True
        reasons.extend(a.message for a in trend_alerts)

    level: TriageLevel = "urgent" if urgent else ("see_doctor_soon" if soon else "routine")
    if not reasons:
        reasons.append("Vitals and screening score within routine educational ranges.")

    return TriageAssessment(level=level, reasons=reasons, trend_alerts=trend_alerts)
