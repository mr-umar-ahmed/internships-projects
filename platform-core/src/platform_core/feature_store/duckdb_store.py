"""DuckDB + Parquet offline/online feature store with point-in-time leakage prevention."""

from __future__ import annotations

import re
from pathlib import Path

import duckdb
import pandas as pd

_VALID_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _validate_identifier(name: str) -> str:
    if not _VALID_IDENTIFIER_RE.match(name):
        raise ValueError(f"Invalid SQL identifier: {name!r}")
    return name


class DuckDBFeatureStore:
    """Lightweight local feature store backed by Parquet files and DuckDB SQL."""

    def __init__(self, root_dir: Path) -> None:
        self.root_dir = root_dir
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def _parquet_path(self, feature_group: str) -> Path:
        safe_name = _validate_identifier(feature_group)
        return self.root_dir / f"{safe_name}.parquet"

    def write_features(
        self,
        feature_group: str,
        df: pd.DataFrame,
        *,
        entity_col: str,
        timestamp_col: str,
    ) -> Path:
        """Persist a feature DataFrame to Parquet after verifying key columns."""
        _validate_identifier(entity_col)
        _validate_identifier(timestamp_col)
        if entity_col not in df.columns or timestamp_col not in df.columns:
            raise ValueError(f"DataFrame must contain '{entity_col}' and '{timestamp_col}'")

        normalized = df.copy()
        normalized[timestamp_col] = pd.to_datetime(normalized[timestamp_col], utc=True)
        out_path = self._parquet_path(feature_group)
        normalized.to_parquet(out_path, index=False)
        return out_path

    def get_historical_features(
        self,
        feature_group: str,
        entity_df: pd.DataFrame,
        *,
        entity_col: str,
        entity_timestamp_col: str,
        feature_cols: list[str],
        feature_timestamp_col: str = "event_timestamp",
    ) -> pd.DataFrame:
        """Point-in-time AS-OF join: retrieves latest features <= entity timestamp only."""
        _validate_identifier(entity_col)
        _validate_identifier(entity_timestamp_col)
        _validate_identifier(feature_timestamp_col)
        validated_features = [_validate_identifier(col) for col in feature_cols]

        parquet_path = self._parquet_path(feature_group)
        if not parquet_path.exists():
            raise FileNotFoundError(f"Feature group '{feature_group}' not found at {parquet_path}")

        entities = entity_df.copy()
        entities[entity_timestamp_col] = pd.to_datetime(entities[entity_timestamp_col], utc=True)
        entities["_row_order"] = range(len(entities))

        feature_select = ", ".join(f'f."{col}"' for col in validated_features)
        query = f"""
            SELECT e.*, {feature_select}
            FROM entities e
            LEFT JOIN read_parquet('{parquet_path.as_posix()}') f
              ON e."{entity_col}" = f."{entity_col}"
             AND f."{feature_timestamp_col}" <= e."{entity_timestamp_col}"
            QUALIFY ROW_NUMBER() OVER (
                PARTITION BY e."_row_order"
                ORDER BY f."{feature_timestamp_col}" DESC NULLS LAST
            ) = 1
            ORDER BY e."_row_order"
        """  # noqa: S608
        with duckdb.connect(database=":memory:") as conn:
            conn.register("entities", entities)
            result_df = conn.execute(query).df()
        return result_df.drop(columns=["_row_order"])

    def get_online_features(
        self,
        feature_group: str,
        entity_ids: list[str],
        *,
        entity_col: str,
        feature_cols: list[str],
        timestamp_col: str = "event_timestamp",
    ) -> pd.DataFrame:
        """Fetch latest materialized feature row per entity for low-latency serving."""
        _validate_identifier(entity_col)
        _validate_identifier(timestamp_col)
        validated_features = [_validate_identifier(col) for col in feature_cols]
        parquet_path = self._parquet_path(feature_group)
        if not parquet_path.exists():
            raise FileNotFoundError(f"Feature group '{feature_group}' not found at {parquet_path}")

        if not entity_ids:
            return pd.DataFrame(columns=[entity_col, *validated_features])

        feature_select = ", ".join(f'"{col}"' for col in validated_features)
        ids_df = pd.DataFrame({entity_col: entity_ids})
        query = f"""
            SELECT f."{entity_col}", {feature_select}
            FROM read_parquet('{parquet_path.as_posix()}') f
            INNER JOIN ids_df i ON f."{entity_col}" = i."{entity_col}"
            QUALIFY ROW_NUMBER() OVER (
                PARTITION BY f."{entity_col}"
                ORDER BY f."{timestamp_col}" DESC
            ) = 1
        """  # noqa: S608
        with duckdb.connect(database=":memory:") as conn:
            conn.register("ids_df", ids_df)
            return conn.execute(query).df()
