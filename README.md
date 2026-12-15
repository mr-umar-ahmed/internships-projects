# Next-Gen ML Platform Monorepo (`internships-projects`)

> [!IMPORTANT]
> **NOT A MEDICAL DEVICE.** **VitalSense** is an educational and research platform trained exclusively on public and synthetic datasets. Never use it for clinical diagnosis, prognosis, triage, or medical treatment.

Two 2021-era standalone ML notebooks/scripts—**(1) Smart Healthcare Assistant** and **(2) Dynamic Pricing with Reinforcement Learning**—re-architected into a unified, CPU-first monorepo powered by a shared `platform-core`.

---

## Problem Statement

Most portfolio ML projects stop at single-file classification accuracy on static CSVs without calibration, uncertainty deferral, proxy discrimination checks, drift monitoring, persistence, or reproducible CI. This monorepo demonstrates end-to-end production ML engineering across **healthcare decision support (`VitalSense`)** and **sequential pricing optimization (`PriceMind`)**, connected via a strict non-clinical **diagnostic lab bridge (`lab-demand-pricing`)**—built entirely with free open-source tools running locally on a laptop.

---

## Architecture Overview

```mermaid
flowchart LR
    DS["Public & Synthetic Cohorts<br/>(PIMA, Heart, CKD, Synthea, M5, Olist, Retailrocket)"] --> DC["platform-core/data_contracts<br/>(Pydantic v2 + Pandera + Proxy Bans)"]
    DC --> FS["platform-core/feature_store<br/>(DuckDB / Parquet + Feast OSS)"]
    FS --> TR["Training, Tuning & MLflow<br/>(Hydra + Seed Determinism + ONNX INT8)"]
    TR --> SRV["platform-core/serving<br/>(FastAPI + JWT RBAC + PostgreSQL/Alembic + OTel/Prometheus)"]
    SRV --> VS["VitalSense<br/>(Baselines, Multi-Task, Survival, Conformal, Flower FL + Opacus DP, Fairlearn, SHAP/DiCE)"]
    SRV --> PM["PriceMind<br/>(Market Sim, LightGBM Quantile, Bandits, SAC/CQL/IQL, DR-OPE, CUPED A/B, MARL)"]
    PM --> BR["bridge/lab-demand-pricing<br/>(Slot/Bundle/Reagent Pricing — Zero Health/Urgency Features)"]
    VS --> UI["Next.js 15 Dashboard (Optional Vercel Preview) + Offline PWA (en/hi/kn/ur)"]
    PM --> UI
    SRV --> OBS["Evidently Drift Detector + Grafana Alerts + Model Degraded Banner"]
```

---

## Reproducible Benchmarks

> Every number below is generated directly by scripts in this repo. Re-run `py -3.12 -m uv run python scripts/reproduce_results.py` (or `--full` to re-execute every trainer) to refresh these tables and `data/artifacts/platform_benchmarks.json`.

<!-- BENCHMARK_TABLE_START -->
### VitalSense Tabular & Multimodal Benchmarks
| Dataset / Task | Model | Primary Metric | Calibration / Privacy / Fairness |
| :--- | :--- | :--- | :--- |
| `pima_diabetes` (stratified) | `logistic_regression` | AUROC=0.8057, PR-AUC=0.6183 | Calibrated Brier=0.1761, ECE=0.0785 |
| `pima_diabetes` (stratified) | `xgboost` | AUROC=0.8192, PR-AUC=0.6622 | Calibrated Brier=0.1634, ECE=0.0446 |
| `pima_diabetes` (stratified) | `lightgbm` | AUROC=0.7853, PR-AUC=0.6034 | Calibrated Brier=0.1779, ECE=0.0511 |
| `pima_diabetes` (stratified) | `catboost` | AUROC=0.8164, PR-AUC=0.6592 | Calibrated Brier=0.1626, ECE=0.0556 |
| Synthetic Cohort (`diabetes`) | `MultiTaskRiskNet` | AUROC=1.0000 | Conformal Cov=0.8958, Defer=0.1042 |
| Synthetic Cohort (`hypertension`) | `MultiTaskRiskNet` | AUROC=1.0000 | Conformal Cov=0.9792, Defer=0.0208 |
| Synthetic Cohort (`cvd`) | `MultiTaskRiskNet` | AUROC=0.9981 | Conformal Cov=1.0000, Defer=0.2292 |
| Synthetic Cohort (`ckd`) | `MultiTaskRiskNet` | AUROC=0.7560 | Conformal Cov=0.9375, Defer=0.6250 |
| Synthetic 4-Hospital FL | `FedAvg + Opacus DP-SGD` | AUROC=0.8622 (Central=0.9384) | epsilon=8.3032, delta=1e-05 |
| Demographic Fairness (Region) | `ThresholdOptimizer` | Accuracy=0.7929 | EO Gap: 0.2537 -> 0.1675 |

### PriceMind Baselines, Constrained RL & Bridge Benchmarks
| Policy / Engine | Revenue / Mean Quote | Profit / Objective | Safety & Constraints |
| :--- | :--- | :--- | :--- |
| `fixed_price` | Rs 450,000 | Profit Rs 180,000 | Stockouts=11 |
| `forecast_optimizer` | Rs 491,015 | Profit Rs 221,015 | Stockouts=10 |
| `sb3_ppo` | Rs 457,637 | Profit Rs 187,637 | Constraint Violation=0.0% |
| `sb3_sac` | Rs 524,484 | Profit Rs 298,284 | Constraint Violation=0.0% |
| `sb3_dqn` | Rs 539,450 | Profit Rs 269,450 | Constraint Violation=0.0% |
| `offline_cql` | Rs 472,500 | Profit Rs 202,500 | Constraint Violation=0.0% |
| `offline_iql` | Rs 454,100 | Profit Rs 184,100 | Constraint Violation=0.0% |
| `LabDemandPricingEngine` (Bridge) | Mean Rs 1107.68 (30 slots) | Slot Var: 0.06126 -> 0.02890 | Zero Clinical/Urgency Fields |
| `ONNXPredictor` (INT8 CPU) | 4.73 KB model | p50=0.061 ms, p95=0.085 ms | FP32 vs PyTorch max diff=0.0 |
<!-- BENCHMARK_TABLE_END -->

---

## Quickstart (< 10 Minutes on Laptop CPU)

Requires **Python 3.12**, **uv**, and **Node.js 20+** (optional **Docker** for Postgres/Redis/MLflow/Grafana):

```bash
# 1. Install all workspace packages & dependencies
py -3.12 -m uv sync --all-packages

# 2. Run the < 10 minute end-to-end demo across VitalSense, PriceMind, Lab Bridge & Monitoring
make demo

# 3. Recompute & refresh the benchmark table above from local scripts
make benchmarks

# 4. Run full quality gates (ruff, black, mypy, pytest >= 80% coverage)
make lint
make typecheck
make test-cov
```

### Hybrid Local-Backend + Vercel Frontend Option

- **Full Local Stack:** Start backing infrastructure via `docker compose -f infra/docker-compose.yml up -d` (add `--profile observability` for Prometheus & Grafana), apply migrations via `alembic -c infra/alembic.ini upgrade head`, run FastAPI with `py -3.12 -m uv run uvicorn platform_core.serving.gateway:app --reload`, and launch the dashboard with `npm --prefix apps/web run dev`.
- **Optional Recruiter UI Preview on Vercel:** Connect only `apps/web` to Vercel Hobby using [apps/web/vercel.json](apps/web/vercel.json) (`NEXT_PUBLIC_DEMO_MODE=true`) while keeping the stateful ML/FastAPI/PostgreSQL backend strictly local.

---

## Monorepo Layout & Key Docs

- [`platform-core/`](platform-core/): Data contracts, DuckDB/Feast feature store, trainer, MLflow registry, FastAPI gateway, SQLAlchemy/Alembic DB, ONNX INT8 export, SHAP/LIME/DiCE/calibration, OpenTelemetry/Prometheus observability, Evidently drift checks, Opacus DP-SGD, PII scrubber, and k-anonymity gates.
- [`products/vitalsense/`](products/vitalsense/): Healthcare screening baselines, FT-Transformer + 1D-CNN-GRU multi-task network, survival analysis (Cox/DeepSurv), conformal deferral, conservative clinical triage, WHO/ICMR-NIN/ADA prevention plans, FHIR R4 / ABDM mock adapter, Flower multi-hospital FL, Fairlearn EO mitigation, and red-team safety suite.
- [`products/pricemind/`](products/pricemind/): Calibrated Gymnasium simulator, LightGBM/N-BEATS quantile demand forecasting, LinUCB/Thompson bandits, constrained SB3 PPO/SAC/DQN, offline CQL/IQL, IPS/SNIPS/DR OPE, CUPED sequential A/B tests, Indian MRP cap guardrails, MARL collusion diagnostics, and Fairlearn proxy audits.
- [`bridge/lab-demand-pricing/`](bridge/lab-demand-pricing/): Patient-agnostic lab slot & reagent-expiry pricing ([MEDX_BRIDGE.md](docs/MEDX_BRIDGE.md)).
- [`apps/`](apps/): Next.js 15 TypeScript/Tailwind dashboard ([apps/web](apps/web/package.json)) & offline-first PWA ([apps/mobile-pwa](apps/mobile-pwa/package.json)).
- **Governance & Decisions:** [Architecture Decisions (`docs/DECISIONS.md`)](docs/DECISIONS.md), [DPDP Act 2023 Compliance (`docs/COMPLIANCE.md`)](docs/COMPLIANCE.md), [Model Cards (`docs/MODEL_CARDS.md`)](docs/MODEL_CARDS.md), [FMEA Risk Register (`docs/RISK_REGISTER.md`)](docs/RISK_REGISTER.md), [Demo Script (`docs/DEMO_SCRIPT.md`)](docs/DEMO_SCRIPT.md), and [Resume Bullets (`docs/RESUME_BULLETS.md`)](docs/RESUME_BULLETS.md).

---

## Ethics, Privacy & Limitations

1. **Healthcare Boundaries:** VitalSense uses public (PIMA, Heart, CKD, Stroke) and synthetic cohorts only (`docs/datasheets/vitalsense_clinical_datasets.md`). ABDM/FHIR outputs are local structural mocks (`is_mock_only=True`). Conformal deferral and conservative triage exist for safety research only.
2. **DPDP Act 2023 & Privacy Caveats:** Federated DP-SGD runs synchronously in-process (`secure_mode=False` for laptop iteration speed); enabling cryptographically secure CSPRNG (`secure_mode=True`) and multi-node TLS gRPC is required before real institutional pilots.
3. **Zero Discrimination Pricing:** Protected attributes and geographic proxies (`pincode`, `zip_code`, `gender`, `caste`, `religion`) are rejected by contract (`PROHIBITED_PRICING_ATTRIBUTES`), and lab demand pricing blocks clinical state (`PROHIBITED_CLINICAL_PRICING_FIELDS`) with HTTP `422`.
4. **Simulator Assumptions:** `DynamicPricingMarketEnv` approximates single-SKU iso-elastic demand and heuristic competitor reactions (`baselines_benchmark.json` -> `known_non_realistic_assumptions`); evaluate policies via Doubly Robust OPE confidence intervals and shadow mode before live rollout.
