"""Train and serialize lightweight ONNX INT8 (VitalSense) & LightGBM (PriceMind) serving models."""

from __future__ import annotations

import argparse
from pathlib import Path

from pricemind.api.predictor import train_and_save_demand_forecaster
from vitalsense.api.predictor import train_and_export_screening_onnx

REPO_ROOT = Path(__file__).resolve().parents[1]


def bootstrap_all_models(artifacts_root: str | Path | None = None) -> dict[str, str]:
    """Export ONNX INT8 screening model & LightGBM quantile demand model for live gateway serving."""
    root = Path(artifacts_root) if artifacts_root else (REPO_ROOT / "data" / "artifacts")
    vs_onnx = train_and_export_screening_onnx(root / "vitalsense")
    pm_joblib = train_and_save_demand_forecaster(root / "pricemind")
    return {
        "vitalsense_onnx_int8": str(vs_onnx),
        "pricemind_demand_joblib": str(pm_joblib),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bootstrap VitalSense ONNX & PriceMind serving artifacts."
    )
    parser.add_argument("--artifacts-dir", type=str, default=None)
    args = parser.parse_args()
    out = bootstrap_all_models(args.artifacts_dir)
    print(f"Bootstrapped VitalSense INT8 ONNX -> {out['vitalsense_onnx_int8']}")
    print(f"Bootstrapped PriceMind LightGBM -> {out['pricemind_demand_joblib']}")


if __name__ == "__main__":
    main()
