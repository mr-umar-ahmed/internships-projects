"""Refresh public open-data benchmarks (UCI Cleveland Heart) & calibrated synthetic fixtures."""

from __future__ import annotations

import argparse
from pathlib import Path

from pricemind.data.download import (
    generate_synthetic_m5,
    generate_synthetic_olist,
    generate_synthetic_retailrocket,
)
from vitalsense.data.download import download_uci_cleveland, generate_synthea_indian_cohort

REPO_ROOT = Path(__file__).resolve().parents[1]


def fetch_open_datasets(*, offline_only: bool = False) -> dict[str, str]:
    """Fetch public UCI Heart Cleveland (when online) + regenerate calibrated synthetic fixtures."""
    results: dict[str, str] = {}
    uci_path = REPO_ROOT / "data" / "raw" / "uci_cleveland_heart.csv"
    if not offline_only:
        try:
            saved = download_uci_cleveland(uci_path, timeout_s=12.0)
            results["uci_cleveland"] = f"downloaded:{saved}"
        except Exception as exc:
            results["uci_cleveland"] = f"skipped_offline:{exc}"
    else:
        results["uci_cleveland"] = "skipped_offline_flag"

    cfg_path = REPO_ROOT / "products" / "vitalsense" / "configs" / "synthea_indian_cohort.json"
    cohort_dir = REPO_ROOT / "data" / "artifacts" / "vitalsense" / "synthea_tmp"
    if cfg_path.exists():
        cohort_path, _ = generate_synthea_indian_cohort(cfg_path, cohort_dir)
        results["synthea_indian_cohort"] = str(cohort_path)

    pm_dir = REPO_ROOT / "data" / "fixtures" / "pricemind"
    generate_synthetic_olist(pm_dir)
    generate_synthetic_m5(pm_dir)
    generate_synthetic_retailrocket(pm_dir)
    results["pricemind_fixtures"] = str(pm_dir)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch public open datasets & refresh fixtures.")
    parser.add_argument("--offline-only", action="store_true")
    args = parser.parse_args()
    out = fetch_open_datasets(offline_only=args.offline_only)
    for k, v in out.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
