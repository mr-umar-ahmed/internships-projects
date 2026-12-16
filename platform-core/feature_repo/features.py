"""Feast OSS entity and feature view definitions for VitalSense and PriceMind."""

from __future__ import annotations

from datetime import timedelta

from feast import Entity, FeatureView, Field, FileSource
from feast.types import Float32, Int64, String

patient_entity = Entity(
    name="patient_id",
    join_keys=["patient_id"],
    description="Pseudonymized synthetic/public patient identifier.",
)

sku_entity = Entity(
    name="sku_id",
    join_keys=["sku_id"],
    description="E-commerce SKU identifier.",
)

patient_vitals_source = FileSource(
    name="patient_vitals_parquet",
    path="../../data/feature_store/patient_vitals.parquet",
    timestamp_field="event_timestamp",
)

patient_vitals_view = FeatureView(
    name="patient_vitals_features",
    entities=[patient_entity],
    ttl=timedelta(days=90),
    schema=[
        Field(name="systolic_bp_mmhg", dtype=Float32),
        Field(name="diastolic_bp_mmhg", dtype=Float32),
        Field(name="glucose_mg_dl", dtype=Float32),
        Field(name="heart_rate_bpm", dtype=Float32),
    ],
    online=True,
    source=patient_vitals_source,
)

sku_pricing_source = FileSource(
    name="sku_pricing_parquet",
    path="../../data/feature_store/sku_pricing.parquet",
    timestamp_field="event_timestamp",
)

sku_pricing_view = FeatureView(
    name="sku_pricing_features",
    entities=[sku_entity],
    ttl=timedelta(days=30),
    schema=[
        Field(name="category", dtype=String),
        Field(name="base_cost", dtype=Float32),
        Field(name="mrp_cap", dtype=Float32),
        Field(name="inventory_on_hand", dtype=Int64),
    ],
    online=True,
    source=sku_pricing_source,
)
