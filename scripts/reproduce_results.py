"""Reproduce platform benchmarks and update README.md tables from script outputs."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import torch
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression

from lab_demand_pricing import LabDemandPricingEngine, generate_synthetic_lab_slots
from platform_core.privacy import DPClinicalRiskNet
from platform_core.serving import export_and_quantize_onnx
from vitalsense.evaluation import mitigate_equalized_odds
from vitalsense.federated import compare_centralized_vs_federated

REPO_ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS_DIR = REPO_ROOT / "data" / "artifacts"
README_PATH = REPO_ROOT / "README.md"
START_MARKER = "<!-- BENCHMARK_TABLE_START -->"
END_MARKER = "<!-- BENCHMARK_TABLE_END -->"


def _run_module(module: str) -> None:
    subprocess.run([sys.executable, "-m", module], check=True, cwd=REPO_ROOT)  # noqa: S603


def _load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(
            f"Missing benchmark artifact '{path}'. Re-run with `--full` to generate all artifacts."
        )
    return dict(json.loads(path.read_text(encoding="utf-8")))


def _compute_phase10_11_metrics() -> dict[str, Any]:
    x, y = make_classification(
        n_samples=320,
        n_features=8,
        n_informative=5,
        random_state=17,
    )
    fl_report = compare_centralized_vs_federated(
        x[:240].astype(np.float32),
        y[:240].astype(np.int64),
        x[240:].astype(np.float32),
        y[240:].astype(np.int64),
        num_hospitals=4,
        num_rounds=3,
        noise_multiplier=1.2,
        seed=17,
    )

    rng = np.random.default_rng(123)
    sens = rng.choice(["urban", "rural"], size=400, p=[0.6, 0.4])
    x1 = rng.normal(0.0, 1.0, size=400)
    shift = np.where(sens == "rural", -1.4, 0.8)
    x2 = rng.normal(0.0, 1.0, size=400) + shift
    probs_true = 1.0 / (1.0 + np.exp(-(1.6 * x1 + 0.9 * (x2 - shift))))
    yf = (rng.random(400) < probs_true).astype(int)
    xf = np.column_stack([x1, x2])
    fairness_rep = mitigate_equalized_odds(
        LogisticRegression(random_state=123),
        xf[:260],
        yf[:260],
        sens[:260],
        xf[260:],
        yf[260:],
        sens[260:],
        attribute_name="region",
    )

    with tempfile.TemporaryDirectory() as tmp:
        onnx_rep = export_and_quantize_onnx(
            DPClinicalRiskNet(in_features=8, hidden_dim=16),
            torch.randn(4, 8, dtype=torch.float32),
            Path(tmp),
            model_name="vitalsense_dp",
            benchmark_runs=25,
        )

    lab_df = generate_synthetic_lab_slots(num_days=5, seed=42)
    lab_plan = LabDemandPricingEngine().simulate_load_balancing(lab_df)

    return {
        "federated_dp": fl_report.model_dump(),
        "fairness_mitigation": fairness_rep.model_dump(),
        "onnx_serving": onnx_rep.model_dump(),
        "lab_bridge": {
            "num_slots": len(lab_plan.slot_quotes),
            "variance_before": lab_plan.projected_utilization_variance_before,
            "variance_after": lab_plan.projected_utilization_variance_after,
            "mean_quoted_price_inr": lab_plan.mean_quoted_price_inr,
        },
    }


def _render_markdown_tables(summary: dict[str, Any]) -> str:
    vs_base = summary["vitalsense_baselines"]["runs"]
    vs_deep = summary["vitalsense_deep"]
    pm_base = summary["pricemind_baselines"]["policy_benchmarks"]
    pm_rl = summary["pricemind_rl"]
    fl = summary["phase10_11"]["federated_dp"]
    fair = summary["phase10_11"]["fairness_mitigation"]
    onnx = summary["phase10_11"]["onnx_serving"]
    lab = summary["phase10_11"]["lab_bridge"]

    lines = [
        "### VitalSense Tabular & Multimodal Benchmarks",
        "| Dataset / Task | Model | Primary Metric | Calibration / Privacy / Fairness |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for run in vs_base[:4]:
        lines.append(
            f"| `{run['dataset_name']}` ({run['split_type']}) | `{run['model_family']}` | "
            f"AUROC={run['roc_auc']:.4f}, PR-AUC={run['pr_auc']:.4f} | "
            f"Calibrated Brier={run['calibrated_brier']:.4f}, ECE={run['calibrated_ece']:.4f} |"
        )
    for task_name, task_data in vs_deep["multitask"].items():
        conf = task_data["conformal"]
        lines.append(
            f"| Synthetic Cohort (`{task_name}`) | `MultiTaskRiskNet` | "
            f"AUROC={task_data['roc_auc']:.4f} | "
            f"Conformal Cov={conf['empirical_coverage']:.4f}, Defer={conf['deferral_rate']:.4f} |"
        )
    lines.append(
        f"| Synthetic 4-Hospital FL | `FedAvg + Opacus DP-SGD` | "
        f"AUROC={fl['fedavg_dp']['final_roc_auc']:.4f} (Central={fl['centralized_roc_auc']:.4f}) | "
        f"epsilon={fl['fedavg_dp']['max_client_epsilon']}, delta={fl['fedavg_dp']['delta']} |"
    )
    lines.append(
        f"| Demographic Fairness (Region) | `ThresholdOptimizer` | "
        f"Accuracy={fair['after']['overall_accuracy']:.4f} | "
        f"EO Gap: {fair['before']['equalized_odds_difference']:.4f} -> {fair['after']['equalized_odds_difference']:.4f} |"
    )

    lines.extend(
        [
            "",
            "### PriceMind Baselines, Constrained RL & Bridge Benchmarks",
            "| Policy / Engine | Revenue / Mean Quote | Profit / Objective | Safety & Constraints |",
            "| :--- | :--- | :--- | :--- |",
        ]
    )
    for row in pm_base:
        if row["policy_name"] in {"fixed_price", "forecast_optimizer"}:
            lines.append(
                f"| `{row['policy_name']}` | Rs {row['total_revenue']:,.0f} | "
                f"Profit Rs {row['total_profit']:,.0f} | Stockouts={row['total_stockout_units']} |"
            )
    for row in pm_rl["online_rl"] + pm_rl["offline_rl"]:
        lines.append(
            f"| `{row['policy_name']}` | Rs {row['total_revenue']:,.0f} | "
            f"Profit Rs {row['total_profit']:,.0f} | Constraint Violation={row['constraint_violation_rate']:.1%} |"
        )
    lines.append(
        f"| `LabDemandPricingEngine` (Bridge) | Mean Rs {lab['mean_quoted_price_inr']:.2f} ({lab['num_slots']} slots) | "
        f"Slot Var: {lab['variance_before']:.5f} -> {lab['variance_after']:.5f} | Zero Clinical/Urgency Fields |"
    )
    lines.append(
        f"| `ONNXPredictor` (INT8 CPU) | {onnx['int8_kb']} KB model | "
        f"p50={onnx['p50_latency_ms']} ms, p95={onnx['p95_latency_ms']} ms | "
        f"FP32 vs PyTorch max diff={onnx['max_abs_diff_fp32_vs_torch']} |"
    )
    return "\n".join(lines)


def update_readme_benchmarks(*, full_rerun: bool = False) -> dict[str, Any]:
    """Re-run benchmark suites (optionally full training) and update README tables."""
    if full_rerun:
        for mod in (
            "vitalsense.models.train_baselines",
            "vitalsense.models.train_deep",
            "pricemind.models.train_baselines",
            "pricemind.models.train_rl",
        ):
            _run_module(mod)

    summary = {
        "vitalsense_baselines": _load_json(
            ARTIFACTS_DIR / "vitalsense" / "baselines_benchmark.json"
        ),
        "vitalsense_deep": _load_json(ARTIFACTS_DIR / "vitalsense" / "deep_benchmark.json"),
        "pricemind_baselines": _load_json(ARTIFACTS_DIR / "pricemind" / "baselines_benchmark.json"),
        "pricemind_rl": _load_json(ARTIFACTS_DIR / "pricemind" / "rl_benchmark.json"),
        "phase10_11": _compute_phase10_11_metrics(),
    }
    out_path = ARTIFACTS_DIR / "platform_benchmarks.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    if README_PATH.exists():
        content = README_PATH.read_text(encoding="utf-8")
        if START_MARKER in content and END_MARKER in content:
            pre, rest = content.split(START_MARKER, maxsplit=1)
            _, post = rest.split(END_MARKER, maxsplit=1)
            rendered = _render_markdown_tables(summary)
            README_PATH.write_text(
                f"{pre}{START_MARKER}\n{rendered}\n{END_MARKER}{post}",
                encoding="utf-8",
            )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Reproduce benchmark tables for README.md.")
    parser.add_argument(
        "--full",
        action="store_true",
        help="Re-run all VitalSense and PriceMind training scripts before summarizing.",
    )
    args = parser.parse_args()
    summary = update_readme_benchmarks(full_rerun=args.full)
    print(f"Updated {ARTIFACTS_DIR / 'platform_benchmarks.json'} cleanly.")
    print(
        f"FedAvg+DP AUROC={summary['phase10_11']['federated_dp']['fedavg_dp']['final_roc_auc']}, "
        f"ONNX INT8 p95={summary['phase10_11']['onnx_serving']['p95_latency_ms']}ms"
    )


if __name__ == "__main__":
    main()
