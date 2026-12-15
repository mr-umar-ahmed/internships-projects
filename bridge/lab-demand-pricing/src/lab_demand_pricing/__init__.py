"""Bridge module: Diagnostic lab demand pricing (strictly independent of patient health/urgency)."""

HARD_ETHICS_POLICY: str = (
    "Lab demand pricing may use slot utilization, bundle composition, and reagent expiry ONLY. "
    "Patient health status, diagnosis, risk score, and clinical urgency are strictly prohibited."
)
