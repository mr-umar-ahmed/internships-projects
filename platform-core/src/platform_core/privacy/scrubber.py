"""PII scrubbing and k-anonymity verification utilities."""

from __future__ import annotations

import hashlib
import re

import pandas as pd
from pydantic import BaseModel

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s-]?)?(?:\d[\s-]?){10,12}\b")
_AADHAAR_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
_PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")


class KAnonymityReport(BaseModel):
    """Summary of equivalence-class sizes for k-anonymity verification."""

    k_threshold: int
    min_group_size: int
    violating_groups_count: int
    passes: bool


def scrub_pii_text(text: str) -> str:
    """Redact emails, phone numbers, Aadhaar-like 12-digit IDs, and PAN strings."""
    cleaned = _EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    cleaned = _AADHAAR_RE.sub("[REDACTED_GOV_ID]", cleaned)
    cleaned = _PAN_RE.sub("[REDACTED_TAX_ID]", cleaned)
    cleaned = _PHONE_RE.sub("[REDACTED_PHONE]", cleaned)
    return cleaned


def pseudonymize_columns(
    df: pd.DataFrame,
    columns: list[str],
    *,
    salt: str,
) -> pd.DataFrame:
    """Replace direct identifier columns with deterministic salted SHA-256 prefixes."""
    if not salt:
        raise ValueError("Non-empty salt is required for pseudonymization")
    out = df.copy()
    for col in columns:
        if col in out.columns:
            out[col] = (
                out[col]
                .astype(str)
                .map(lambda v: hashlib.sha256(f"{salt}:{v}".encode()).hexdigest()[:16])
            )
    return out


def check_k_anonymity(
    df: pd.DataFrame,
    quasi_identifiers: list[str],
    *,
    k: int = 5,
) -> KAnonymityReport:
    """Verify every equivalence class on `quasi_identifiers` has at least `k` rows."""
    if k < 1:
        raise ValueError("k must be >= 1")
    if df.empty:
        return KAnonymityReport(
            k_threshold=k,
            min_group_size=0,
            violating_groups_count=0,
            passes=False,
        )
    missing = [col for col in quasi_identifiers if col not in df.columns]
    if missing:
        raise ValueError(f"Quasi-identifier columns missing: {missing}")

    group_sizes = df.groupby(quasi_identifiers, dropna=False).size()
    min_size = int(group_sizes.min())
    violating = int((group_sizes < k).sum())
    return KAnonymityReport(
        k_threshold=k,
        min_group_size=min_size,
        violating_groups_count=violating,
        passes=violating == 0,
    )
