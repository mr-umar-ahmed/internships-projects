"""Tests for DuckDB/Parquet feature store (point-in-time leakage safety) and Feast repo."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest
from feast import FeatureStore

from platform_core.feature_store import DuckDBFeatureStore


def test_duckdb_feature_store_point_in_time_prevents_leakage(tmp_path: Path) -> None:
    store = DuckDBFeatureStore(tmp_path / "fs")
    t0 = datetime(2025, 1, 1, 8, 0, tzinfo=UTC)

    features_df = pd.DataFrame(
        [
            {"patient_id": "p1", "event_timestamp": t0, "glucose_mg_dl": 100.0},
            {
                "patient_id": "p1",
                "event_timestamp": t0 + timedelta(hours=4),
                "glucose_mg_dl": 180.0,
            },
            {
                "patient_id": "p2",
                "event_timestamp": t0 + timedelta(hours=1),
                "glucose_mg_dl": 115.0,
            },
        ]
    )
    store.write_features(
        "patient_vitals",
        features_df,
        entity_col="patient_id",
        timestamp_col="event_timestamp",
    )

    # Query at t0 + 2h: p1 MUST receive 100.0 (not future 180.0 at t0 + 4h!).
    entities = pd.DataFrame(
        [
            {"patient_id": "p1", "label_ts": t0 + timedelta(hours=2)},
            {"patient_id": "p2", "label_ts": t0 + timedelta(hours=2)},
            {"patient_id": "p_missing", "label_ts": t0 + timedelta(hours=2)},
        ]
    )
    joined = store.get_historical_features(
        "patient_vitals",
        entities,
        entity_col="patient_id",
        entity_timestamp_col="label_ts",
        feature_cols=["glucose_mg_dl"],
    )
    assert joined.loc[0, "glucose_mg_dl"] == 100.0
    assert joined.loc[1, "glucose_mg_dl"] == 115.0
    assert pd.isna(joined.loc[2, "glucose_mg_dl"])

    # Online lookup retrieves latest known values (180.0 for p1).
    online = store.get_online_features(
        "patient_vitals",
        ["p1", "p2"],
        entity_col="patient_id",
        feature_cols=["glucose_mg_dl"],
    )
    online_map = dict(zip(online["patient_id"], online["glucose_mg_dl"], strict=True))
    assert online_map["p1"] == 180.0
    assert online_map["p2"] == 115.0


def test_duckdb_feature_store_identifier_and_missing_guards(tmp_path: Path) -> None:
    store = DuckDBFeatureStore(tmp_path / "fs")
    with pytest.raises(ValueError, match="Invalid SQL identifier"):
        store.write_features(
            "bad;drop table",
            pd.DataFrame([{"id": "1", "ts": "2025-01-01"}]),
            entity_col="id",
            timestamp_col="ts",
        )

    with pytest.raises(FileNotFoundError):
        store.get_online_features(
            "missing_group",
            ["1"],
            entity_col="id",
            feature_cols=["val"],
        )


def test_feast_repo_loads_definitions() -> None:
    repo_dir = Path(__file__).resolve().parents[1] / "feature_repo"
    fs = FeatureStore(repo_path=str(repo_dir))
    assert fs.config.project == "internships_ml_platform"
