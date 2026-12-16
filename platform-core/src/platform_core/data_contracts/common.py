"""Shared validation helpers and report models for data contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pandas as pd
import pandera.pandas as pa
from pandera.errors import SchemaErrors
from pydantic import BaseModel, Field


class ContractValidationError(ValueError):
    """Raised when a DataFrame fails Pandera schema validation."""

    def __init__(self, dataset_name: str, errors: list[str]) -> None:
        self.dataset_name = dataset_name
        self.errors = errors
        summary = "; ".join(errors[:5])
        super().__init__(f"Data contract failed for '{dataset_name}': {summary}")


class ValidationReport(BaseModel):
    """Structured outcome of validating a dataset against a Pandera contract."""

    dataset_name: str
    row_count: int = Field(ge=0)
    column_count: int = Field(ge=0)
    valid: bool
    error_count: int = Field(default=0, ge=0)
    errors: list[str] = Field(default_factory=list)
    checked_at_utc: datetime = Field(default_factory=lambda: datetime.now(UTC))


def validate_dataframe(
    df: pd.DataFrame,
    schema: pa.DataFrameSchema,
    dataset_name: str,
    *,
    raise_on_error: bool = False,
) -> ValidationReport:
    """Validate a DataFrame lazily against a Pandera schema and return a structured report."""
    try:
        schema.validate(df, lazy=True)
    except SchemaErrors as exc:
        failure_df: pd.DataFrame = exc.failure_cases
        messages: list[str] = []
        for _, row in failure_df.head(20).iterrows():
            col = row.get("column", "<table_check>")
            check = row.get("check", "unknown_check")
            case = row.get("failure_case", "")
            messages.append(f"column={col} check={check} failure_case={case}")
        if raise_on_error:
            raise ContractValidationError(dataset_name, messages) from exc
        return ValidationReport(
            dataset_name=dataset_name,
            row_count=len(df),
            column_count=len(df.columns),
            valid=False,
            error_count=len(failure_df),
            errors=messages,
        )

    return ValidationReport(
        dataset_name=dataset_name,
        row_count=len(df),
        column_count=len(df.columns),
        valid=True,
        error_count=0,
        errors=[],
    )


def reject_prohibited_columns(
    columns: list[str] | pd.Index[Any],
    prohibited: set[str],
    context_name: str,
) -> None:
    """Fail immediately if prohibited protected, proxy, or clinical columns appear."""
    lowered = {str(col).strip().lower(): str(col) for col in columns}
    hits = sorted(lowered[name] for name in prohibited if name in lowered)
    if hits:
        raise ContractValidationError(
            context_name,
            [f"Prohibited columns present: {', '.join(hits)}"],
        )
