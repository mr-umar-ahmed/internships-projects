# Resume Bullet Drafts (Derived Strictly from Reproducible Repo Code)

> Select and tailor 2–3 bullets depending on the target role (ML Platform / Applied ML / Full-Stack AI). Every claim corresponds directly to implemented modules and reproducible test/benchmark commands in this repo.

### Option A — Principal / Senior ML Platform Architecture
- Re-architected two standalone ML projects into a typed **4-package Python + Next.js monorepo** sharing Pandera/Pydantic data contracts, DuckDB/Feast feature storage, Hydra determinism, MLflow model aliasing, ONNX Runtime INT8 quantization, and SQLAlchemy/Alembic persistence (**93%+ branch test coverage** verified by `ruff`, `mypy`, and GitHub Actions Trivy security scans).
- Instrumented FastAPI serving with OpenTelemetry spans, Prometheus `/metrics` histograms, and **Evidently `DataDriftPreset`** monitoring that triggers an automatic **`MODEL DEGRADED`** UI banner and one-click model rollback, verified under chaos tests (`/ready` HTTP `503` fail-closed checks on DB/model outages).

### Option B — Responsible Healthcare AI (`VitalSense`)
- Built a multi-task clinical risk & survival pipeline (**XGBoost/LightGBM/CatBoost, FT-Transformer + 1D-CNN-GRU, Cox/DeepSurv**) with isotonic calibration, **conformal deferral**, SHAP/Captum/DiCE actionable counterfactuals, and deletion/insertion explanation faithfulness checks in CI.
- Implemented **4-hospital non-IID Flower federated learning** paired with **Opacus Rényi-DP (`DP-SGD`)**, **Fairlearn `ThresholdOptimizer`** equalized-odds mitigation, DPDP Act 2023 consent/erasure APIs, FHIR R4/ABDM mock envelopes, and an automated **adversarial red-team suite** (`allow_inf_nan=False`, missing-vitals clinician deferral).

### Option C — Decision Science & Reinforcement Learning (`PriceMind` & Lab Bridge)
- Engineered a **Gymnasium pricing simulator** grounded against open e-commerce fixtures (`M5`, `Olist`, `Retailrocket`) to benchmark **LightGBM quantile forecasters, LinUCB/Thompson bandits, constrained SB3 PPO/SAC/DQN, and offline CQL/IQL**, evaluated via cross-fitted **Doubly Robust / SNIPS OPE** and CUPED sequential A/B tests.
- Enforced hard pricing ethics and business safety envelopes (Indian **MRP cap**, `0.0%` constraint violations, MAD competitor anomaly screening, MARL collusion risk checks, and Fairlearn `pincode` proxy audits), and extended slot/reagent-expiry load balancing to a clinical-blind **diagnostic lab pricing bridge (`HTTP 422` rejection of patient health fields)**.
