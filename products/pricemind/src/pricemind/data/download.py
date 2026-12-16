"""Dataset downloaders and schema-calibrated synthetic fixtures for PriceMind."""

from __future__ import annotations

import argparse
import os
import subprocess  # noqa: S404
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from platform_core.data_contracts import (
    M5_DEMAND_SCHEMA,
    OLIST_ORDER_ITEM_SCHEMA,
    PROHIBITED_PRICING_ATTRIBUTES,
    RETAILROCKET_EVENT_SCHEMA,
    reject_prohibited_columns,
    validate_dataframe,
)

KAGGLE_DATASET_SLUGS: dict[str, str] = {
    "olist": "olistbr/brazilian-ecommerce",
    "m5": "competitions/m5-forecasting-accuracy",
    "instacart": "psparks/instacart-market-basket-analysis",
    "retailrocket": "retailrocket/ecommerce-dataset",
}


class KaggleCredentialError(RuntimeError):
    """Raised when Kaggle download is requested without local Kaggle credentials."""


def find_repo_root(start: Path | None = None) -> Path:
    """Locate monorepo root containing `pyproject.toml` and `platform-core`."""
    current = (start or Path(__file__)).resolve()
    for parent in [current, *current.parents]:
        if (parent / "pyproject.toml").exists() and (parent / "platform-core").exists():
            return parent
    raise FileNotFoundError("Could not locate monorepo root containing pyproject.toml")


def has_kaggle_credentials(kaggle_json_path: Path | None = None) -> bool:
    """Return True only if Kaggle API credentials are configured locally."""
    if os.getenv("KAGGLE_USERNAME") and os.getenv("KAGGLE_KEY"):
        return True
    cred_path = kaggle_json_path or (Path.home() / ".kaggle" / "kaggle.json")
    return cred_path.exists()


def download_kaggle_dataset(
    dataset_key: str,
    output_dir: Path,
    *,
    kaggle_json_path: Path | None = None,
) -> Path:
    """Invoke Kaggle CLI to download an open e-commerce dataset when credentials exist."""
    if dataset_key not in KAGGLE_DATASET_SLUGS:
        raise ValueError(f"Unknown dataset key: {dataset_key}")
    if not has_kaggle_credentials(kaggle_json_path):
        raise KaggleCredentialError(
            f"Kaggle credentials missing for '{dataset_key}'. Add ~/.kaggle/kaggle.json "
            "or run with `--mode synthetic` for local schema-calibrated fixtures."
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    slug = KAGGLE_DATASET_SLUGS[dataset_key]
    cmd = ["kaggle", "datasets", "download", "-d", slug, "-p", str(output_dir), "--unzip"]
    subprocess.run(cmd, check=True)  # noqa: S603
    return output_dir


def generate_synthetic_olist(output_dir: Path, n_rows: int = 200, seed: int = 42) -> Path:
    """Generate deterministic Olist-schema order-item data with no protected attributes."""
    rng = np.random.default_rng(seed)
    categories = ["electronics", "health_beauty", "home_appliances", "fashion_bags"]
    base_time = datetime(2024, 1, 1, tzinfo=UTC)
    rows = []
    for idx in range(n_rows):
        cat = str(rng.choice(categories))
        price = round(float(rng.uniform(120.0, 2400.0)), 2)
        rows.append(
            {
                "order_id": f"ORD-{idx + 1:05d}",
                "product_id": f"SKU-{(idx % 25) + 1:03d}",
                "category": cat,
                "price": price,
                "freight_value": round(float(rng.uniform(15.0, 120.0)), 2),
                "order_purchase_timestamp": (base_time + timedelta(hours=idx * 3)).isoformat(),
                "delivery_delay_days": round(float(rng.normal(0.5, 2.5)), 2),
            }
        )
    df = pd.DataFrame(rows)
    reject_prohibited_columns(df.columns, PROHIBITED_PRICING_ATTRIBUTES, "synthetic_olist")
    validate_dataframe(df, OLIST_ORDER_ITEM_SCHEMA, "synthetic_olist", raise_on_error=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / "olist_synthetic.csv"
    df.to_csv(out_path, index=False)
    return out_path


def generate_synthetic_m5(output_dir: Path, n_days: int = 90, seed: int = 42) -> Path:
    """Generate deterministic M5-schema daily demand records with seasonality spikes."""
    rng = np.random.default_rng(seed)
    start = datetime(2024, 9, 1, tzinfo=UTC)
    items = [("FOODS_1_001", "FOODS", 65.0), ("HOUSEHOLD_1_002", "HOUSEHOLD", 240.0)]
    rows = []
    for day in range(n_days):
        dt = start + timedelta(days=day)
        is_event = int(day in range(45, 52) or dt.weekday() >= 5)
        for item_id, cat_id, base_price in items:
            price = round(base_price * float(rng.uniform(0.85, 1.15)), 2)
            demand_mean = max(
                1.0, (25.0 if cat_id == "FOODS" else 12.0) * (1.35 if is_event else 1.0)
            )
            units = int(rng.poisson(demand_mean * (base_price / price) ** 1.3))
            rows.append(
                {
                    "item_id": item_id,
                    "store_id": "IN_BLR_1",
                    "cat_id": cat_id,
                    "date": dt.date().isoformat(),
                    "sell_price": price,
                    "sales_units": units,
                    "is_event_day": is_event,
                }
            )
    df = pd.DataFrame(rows)
    reject_prohibited_columns(df.columns, PROHIBITED_PRICING_ATTRIBUTES, "synthetic_m5")
    validate_dataframe(df, M5_DEMAND_SCHEMA, "synthetic_m5", raise_on_error=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / "m5_synthetic.csv"
    df.to_csv(out_path, index=False)
    return out_path


def generate_synthetic_retailrocket(output_dir: Path, n_events: int = 300, seed: int = 42) -> Path:
    """Generate deterministic Retailrocket-schema clickstream events."""
    rng = np.random.default_rng(seed)
    base_ms = 1_700_000_000_000
    events = ["view", "addtocart", "transaction"]
    probs = [0.76, 0.16, 0.08]
    rows = [
        {
            "timestamp_ms": base_ms + idx * 15_000,
            "visitor_id": f"VIS-{(idx % 60) + 1:04d}",
            "event": str(rng.choice(events, p=probs)),
            "item_id": f"SKU-{(idx % 25) + 1:03d}",
        }
        for idx in range(n_events)
    ]
    df = pd.DataFrame(rows)
    reject_prohibited_columns(df.columns, PROHIBITED_PRICING_ATTRIBUTES, "synthetic_retailrocket")
    validate_dataframe(df, RETAILROCKET_EVENT_SCHEMA, "synthetic_retailrocket", raise_on_error=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / "retailrocket_synthetic.csv"
    df.to_csv(out_path, index=False)
    return out_path


def main() -> int:
    """CLI entrypoint for PriceMind data download and synthetic fixture generation."""
    parser = argparse.ArgumentParser(description="PriceMind dataset downloader and fixtures.")
    parser.add_argument("--mode", choices=["synthetic", "kaggle"], default="synthetic")
    parser.add_argument(
        "--dataset",
        choices=["olist", "m5", "instacart", "retailrocket", "all"],
        default="all",
    )
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()

    root = find_repo_root()
    if args.mode == "kaggle":
        out = args.output_dir or (root / "data" / "raw" / "pricemind")
        targets = (
            ["olist", "m5", "instacart", "retailrocket"]
            if args.dataset == "all"
            else [args.dataset]
        )
        for key in targets:
            download_kaggle_dataset(key, out / key)
            print(f"Downloaded Kaggle dataset: {key} -> {out / key}")
        return 0

    fixture_dir = args.output_dir or (root / "data" / "fixtures" / "pricemind")
    p1 = generate_synthetic_olist(fixture_dir)
    p2 = generate_synthetic_m5(fixture_dir)
    p3 = generate_synthetic_retailrocket(fixture_dir)
    print(f"Generated PriceMind synthetic fixtures: {p1.name}, {p2.name}, {p3.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
