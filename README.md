# Next-Gen ML Platform Monorepo (`internships-projects`)

> [!IMPORTANT]
> **NOT A MEDICAL DEVICE.** **VitalSense** is an educational and research prototype trained exclusively on public and synthetic datasets. It must **never** be used for clinical diagnosis, medical triage, or treatment decisions.

Upgrading two legacy 2021-era ML projects—**(1) Smart Healthcare Assistant** and **(2) Dynamic Pricing with Reinforcement Learning**—into a unified, production-grade monorepo powered by a shared `platform-core`.

---

## Architecture Overview

```mermaid
flowchart LR
    DS["Public & Synthetic Datasets<br/>(UCI, Synthea, Olist, M5, Retailrocket)"] --> DC["platform-core/data_contracts<br/>(Pydantic v2 + Pandera)"]
    DC --> FS["platform-core/feature_store<br/>(DuckDB / Parquet + Feast) [Phase 2]"]
    FS --> TR["platform-core/training + MLflow<br/>[Phase 2-8]"]
    TR --> SRV["platform-core/serving<br/>(FastAPI + ONNX + RBAC) [Phase 2/9]"]
    SRV --> VS["VitalSense API & XAI<br/>(Multi-task, Conformal, SHAP/DiCE)"]
    SRV --> PM["PriceMind API & Guardrails<br/>(Simulator, Bandits, RL, OPE, A/B)"]
    PM --> BR["Bridge: Lab-Demand-Pricing<br/>(Zero Health/Urgency Features)"]
    VS --> UI["Next.js Dashboard + Offline PWA<br/>[Phase 9]"]
    PM --> UI
```

## Monorepo Structure

- `platform-core/`: Shared ML platform (`data_contracts`, `feature_store`, `training`, `registry`, `serving`, `privacy`, plus Phase 3+ `explain`, `monitoring`, `observability`).
- `products/vitalsense/`: Responsible healthcare risk, uncertainty, survival, and XAI assistant (Phase 3–5).
- `products/pricemind/`: Calibrated market simulator, demand forecaster, contextual bandits, constrained/offline RL, OPE, and A/B testing engine (Phase 6–8).
- `bridge/lab-demand-pricing/`: Diagnostic lab slot/bundle/reagent-expiry pricing with strict exclusion of patient clinical state (Phase 11).
- `apps/`: Next.js dashboard & offline-first mobile PWA (Phase 9).
- `infra/`: Docker Compose (`postgres`, `redis`, `mlflow`), Alembic migrations, Kubernetes & monitoring manifests.
- `docs/`: Architecture docs, `DECISIONS.md` (ADRs), `datasheets/`, model cards, compliance & threat model.
- `legacy/`: Original 2021 projects preserved for reference.

---

## Quickstart (Phase 1 & Phase 2)

Requires **Python 3.12** and **uv** (`py -3.12 -m pip install uv`):

```bash
# 1. Install all workspace packages into .venv
py -3.12 -m uv sync --all-packages

# 2. Run linter, formatter check, static type check, and tests (>=80% coverage)
py -3.12 -m uv run ruff check platform-core products bridge
py -3.12 -m uv run black --check platform-core products bridge
py -3.12 -m uv run mypy platform-core products bridge
py -3.12 -m uv run pytest --cov=platform_core --cov=vitalsense --cov=pricemind --cov=lab_demand_pricing --cov-report=term-missing --cov-fail-under=80

# 3. Audit bundled VitalSense datasets & generate PriceMind synthetic fixtures
py -3.12 -m uv run python -m vitalsense.data.audit
py -3.12 -m uv run python -m pricemind.data.download --mode synthetic
```

---

## Reproducible Benchmarks

> *No metrics are reported yet.* Per project rules, every number in this table will be populated strictly by automated benchmark scripts starting in **Phase 3 (VitalSense Baselines)** and **Phase 6 (PriceMind Baselines)**.

## Ethics, Privacy & Limitations

- **Medical Disclaimer:** Public/synthetic data only (PIMA, UCI Heart/CKD, Stroke, Synthea Indian-style synthetic cohort). Conformal deferral and conservative triage rules are educational demonstrations, not medical advice.
- **Fairness in Pricing:** Protected attributes and geographic proxies (e.g., `pincode`, `gender`, `race`, `religion`) are blocked at the schema contract layer (`PROHIBITED_PRICING_ATTRIBUTES`), and diagnostic lab pricing strictly excludes patient health or urgency attributes (`PROHIBITED_CLINICAL_PRICING_FIELDS`).
