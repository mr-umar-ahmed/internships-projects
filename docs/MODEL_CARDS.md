# Model Cards

All metrics referenced in this repository come strictly from scripts reproducible inside the repo (`pytest`, `make train-vitalsense`, `make train-pricemind`, and Phase 10 evaluation modules).

---

## 1. VitalSense Multi-Task Clinical Screening & Federated DP Models

### Model Overview
- **Model Family:**
  - Tabular Baselines: Logistic Regression, XGBoost, LightGBM, CatBoost (`vitalsense/models/tabular.py`)
  - Multimodal Deep Network: FT-Transformer (tabular) + 1D-CNN-GRU (time-series vitals) with Uncertainty-Weighted Multi-Task head for Diabetes, Hypertension, CVD, and CKD (`vitalsense/models/deep.py`)
  - Federated DP Classifier: `DPClinicalRiskNet` trained across 3–5 non-IID hospital clients via Flower `FedAvg` + Opacus `DP-SGD` (`vitalsense/federated/simulation.py`)
  - Uncertainty & Escalation: MC-Dropout, Deep Ensembles, Conformal Prediction sets, Isotonic/Platt Calibration, and Conservative Triage (`vitalsense/models/uncertainty.py`, `vitalsense/clinical/triage.py`)
- **Intended Use:** Educational healthcare AI demonstration, model interpretability research (SHAP/Captum/DiCE counterfactuals), and privacy-preserving federated learning simulation.
- **Out-of-Scope / Prohibited Use:** **NOT A MEDICAL DEVICE.** Never deploy for autonomous triage, real patient diagnosis, emergency dispatch, or insurance underwriting.

### Training & Evaluation Data
- **Public Benchmarks:** PIMA Indians Diabetes, UCI Heart Disease (Cleveland), Stroke & CKD open cohorts (strictly split at patient level / temporal / external cohort with no leakage).
- **Synthetic Cohorts:** Simulated longitudinal CGM/BP/SpO2 trajectories with realistic missingness and drift (`vitalsense/data/vitals_simulator.py`), documented in [vitalsense_clinical_datasets.md](datasheets/vitalsense_clinical_datasets.md).

### Ethical, Fairness & Privacy Safeguards
- **Fairlearn Audits:** Evaluated for equalized odds gap and selection rate disparity across demographic slices (`age_band`, `sex`, `region`) and mitigated via `ThresholdOptimizer(constraints="equalized_odds")`.
- **Differential Privacy:** Cumulative Rényi-DP `(epsilon, delta=1e-5)` tracked across all federated communication rounds; exact privacy-utility deltas reported alongside centralized baselines.
- **Faithfulness & Safety Gates:** Explanation deletion/insertion faithfulness tests, out-of-range `422` validation, DBP>=SBP ordering checks, and missing-vitals fail-safe deferral (`defer_to_clinician=True`).

---

## 2. PriceMind Demand Forecaster & Constrained RL Pricing Engine

### Model Overview
- **Model Family:**
  - Demand Forecaster: LightGBM Quantile Regression (`q10`, `q50`, `q90`) (`pricemind/models/demand.py`)
  - Online Contextual Bandits: `LinUCBBanditPolicy`, `LinearThompsonSamplingPolicy` (`pricemind/models/bandits.py`)
  - Constrained & Offline RL: Stable-Baselines3 `PPO`/`SAC`/`DQN` wrapped in `ConstrainedPricingEnv`, plus pure-offline PyTorch `CQL` & `IQL` validated with cross-fitted Doubly Robust & SNIPS OPE (`pricemind/models/rl_agents.py`, `offline_rl.py`, `ope.py`)
- **Intended Use:** Educational e-commerce pricing optimization research, counterfactual OPE policy evaluation, CUPED sequential A/B simulation, and competitive MARL collusion diagnostics.
- **Out-of-Scope / Prohibited Use:** Personalized price discrimination using customer demographics, location proxies (`pincode`), or patient medical conditions/urgency.

### Safety, Business & Fairness Controls
- **Hard Guardrail Envelope:** Enforces Indian `mrp_cap`, margin floor (`min_margin_pct`), max daily change (`max_daily_delta_pct`), brand floor, and cooldown windows (`0.0%` violation rate inside `ConstrainedPricingEnv`).
- **Competitor Poison Screening:** Robust MAD z-score filter rejects scraped price spikes/glitches before policy inference (`detect_competitor_price_anomaly`).
- **MARL Monitoring:** Two-seller Bertrand competition audit flags price wars and Calvano supra-competitive collusion indices (`simulate_competing_sellers`).
