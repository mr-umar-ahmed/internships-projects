# Changelog

All notable changes to this monorepo are documented per phase.

## [1.1.0-phase-b] - Guided Interface Layer & Zero-Jargon Explanations (`apps/web`)
### Added / Changed
- **Onboarding & Interactive Product Tours (`GuideContext`, `OnboardingModal`, `ProgressChecklist`):** Added persistent role-based onboarding (`I'm a Patient`, `I'm a Doctor`, `I run a Shop`, `I run a Lab`), MIT-licensed `driver.js` spotlight walkthroughs with Next/Skip/Tour replay (`? Tour`), and a corner progress tracker across 6 core explorations.
- **Plain-Language Layer & Glossary (`/glossary`):** Added `"What is this?"` plain-language banners with everyday analogies and India context in `EN`, `HI`, `KN`, and `UR` (`# TODO(umar):` core concept copy hooks in `apps/web/src/lib/guideCopy.ts`), hover+click-pinned `JargonTooltip` definitions across cards and workspace panels, global `Simple view / Technical view` switch, word explanations on verified benchmark cards (`formatMetricInWords`), and a searchable 18-term `/glossary` page with an `"Explain like I'm 12"` toggle.
- **Pipeline Transparency (`ExecutionTracePanel`):** Added an expandable 6-stage `"What just happened?"` pipeline trace (`Input -> Validation -> Model -> Safety Check -> Explanation -> Output`) with real millisecond timings and explicit `"Live API"` vs `"Browser demo (simulated)"` labeling.
- **Tests & Responsive Fixes:** Fixed hero test-count pill accuracy (`CraftArtwork.tsx`), verified desktop & `390px` responsive wrapping (`Navbar.tsx` + horizontal mobile module pills), and expanded `apps/web/tests/ui.test.tsx` to 7 passing Vitest assertions.

## [1.0.0] - Full-Stack Craft Editorial UI & End-to-End Model Serving
### Added / Changed
- **Backend Model Serving & Gateway Wiring:** Added `VitalSenseServingPredictor` (`vitalsense_screening.int8.onnx` CPU inference) and `PriceMindServingPredictor` (`LightGBMQuantileForecaster` optimization), mounted `/api/v1/lab-pricing/quote` on `platform_core.serving.gateway`, enabled `REDIS_URL` cache selection & `ALLOWED_ORIGINS` CORS support for Vercel preview integration, and added `scripts/bootstrap_models.py` + `scripts/fetch_open_data.py`.
- **Docker, Compose, K8s & CI:** Updated `infra/docker/Dockerfile.api` to launch `create_platform_gateway --factory`, added `api` service to `infra/docker-compose.yml`, added Kubernetes manifests (`infra/k8s/mlplatform-api.yaml`), and enabled CI runs on `feat/**` branches + Vitest frontend checks.
- **Craft Editorial UI (`apps/web`) & PWA (`apps/mobile-pwa`):** Redesigned `/` with a daylight Craft.do aesthetic (floating pill navbar, sky paper-collage hero + rising app window, `#BDCEF9` periwinkle / `#FCE786` butter / `#9CE2B5` mint showcase blocks, interactive benchmark cards, contrasting tiers), added `/workspace` wired via typed `apiClient.ts` with fallback mode, added Vitest UI tests, and added `apps/mobile-pwa/public/index.html`.

## [0.12.0] - Phase 12 (Final Polish, Reproducible Benchmarks, `make demo` & Recruiter Artifacts)
### Added
- `scripts/reproduce_results.py` (`make benchmarks`): Runs/aggregates VitalSense, PriceMind, Flower+Opacus DP-SGD, Fairlearn EO mitigation, ONNX INT8 latency, and Lab-Demand-Pricing metrics to `data/artifacts/platform_benchmarks.json` and auto-updates `README.md` benchmark tables.
- `scripts/run_demo.py` (`make demo`): Under-10-minute end-to-end showcase across VitalSense triage/FHIR, PriceMind MRP guardrails, Lab-Demand-Pricing smoothing, and Prometheus/OpenTelemetry observability.
- `README.md` (final architecture Mermaid diagram, ethics/limitations, reproducible benchmarks, quickstart, hybrid Vercel frontend guide), `apps/web/vercel.json`, `docs/DEMO_SCRIPT.md`, `docs/RESUME_BULLETS.md`, and `ADR-039`.

## [0.11.0] - Phase 11 (Observability, ONNX INT8, Load/Chaos Tests & Lab Demand Pricing Bridge)
### Added
- `platform_core.observability`: OpenTelemetry `TracerProvider` + `InMemorySpanBuffer` (`tracing.py`) and Prometheus `/metrics` middleware (`metrics.py`) with `X-Trace-Id`, `X-Request-Latency-Ms`, and documented `p50=25ms` / `p95=80ms` latency budgets.
- `platform_core.monitoring`: Evidently `DataDriftPreset` drift detector (`evaluate_data_drift`) and `check_feature_staleness`, wired to `/api/v1/monitoring/status`, `/api/v1/monitoring/drift-check`, and the automatic `MODEL DEGRADED` alert banner in `apps/web/src/app/page.tsx`.
- `platform_core.serving.onnx_runtime`: FP32 ONNX export, INT8 dynamic quantization, numerical parity checks, and CPU p50/p95 latency benchmarking.
- `infra/observability/` & `infra/locust/`: Prometheus scrape/alert configs (`alerts.yml`), Grafana dashboard JSON, compose `observability` profile, Locust load-test script (`locustfile.py`), and gateway `/ready` chaos probes (`HTTP 503` on model server or DB outage).
- `bridge/lab-demand-pricing` & `docs/MEDX_BRIDGE.md`: Patient-agnostic `LabDemandPricingEngine` (off-peak slots, bundles, reagent-expiry discounts, peak smoothing), RBAC FastAPI router, and MedX offline-first integration guide enforcing `PROHIBITED_CLINICAL_PRICING_FIELDS`.

## [0.10.0] - Phase 10 (Federated Learning, Opacus DP-SGD, Fairlearn Audits, Red-Team & Compliance)
### Added
- `platform_core.privacy.dp_trainer`: Opacus-validated `DPClinicalRiskNet`, centralized baseline trainer, and `train_dp_sgd_classifier` with Rényi-DP `(epsilon, delta)` accounting and `# TODO(umar):` hook.
- `vitalsense.federated`: Non-IID Dirichlet multi-hospital splitter (`partition_non_iid_hospitals`), `HospitalFlowerClient` (`flwr.client.NumPyClient`), Flower `FedAvg` multi-round orchestrator, and `compare_centralized_vs_federated` benchmark with persistent client privacy budgets.
- `vitalsense.evaluation.fairness`: Fairlearn `MetricFrame` equalized-odds auditing (`audit_fairlearn_classifier`) and `ThresholdOptimizer` mitigation (`mitigate_equalized_odds`) with `# TODO(umar):` hook.
- `pricemind.fairness.audit`: Added Fairlearn `audit_pricemind_fairlearn_parity` verifying premium-price demographic parity across proxy cohorts.
- `vitalsense.evaluation.redteam` & schema safety hardening: Added `allow_inf_nan=False` on VitalSense DTOs, forced clinician deferral (`defer_to_clinician=True`) when core vitals are missing, and added adversarial red-team test suites for both products.
- `docs/COMPLIANCE.md`, `docs/MODEL_CARDS.md`, `docs/RISK_REGISTER.md` (FMEA table), and `ADR-033`–`ADR-035` in `docs/DECISIONS.md`.

## [0.9.0] - Phase 9 (APIs, Auth, PostgreSQL/Alembic, Clinical Suite, Next.js Dashboard & Offline PWA)
### Added
- `platform_core.serving.db` & `infra/alembic/`: SQLAlchemy 2.0 ORM (`consent_records`, `audit_logs`, `doctor_feedback`, `pricing_approvals`, `shadow_logs`) and initial Alembic migration (`0001_initial_tables`).
- `vitalsense.clinical`: Sensitivity-first triage + longitudinal trend alerts (`triage.py`), WHO/ICMR-NIN/ADA prevention plans + educational what-if simulator (`prevention.py`), and FHIR R4 Bundle + ABDM mock adapter (`fhir_abdm.py`).
- `vitalsense.api`, `pricemind.api` & `platform_core.serving.gateway`: RBAC-protected FastAPI endpoints for consent/DPDP erasure, screening, doctor overrides, FHIR export/import, pricing quotes, approvals, shadow logs, A/B eval, and MLOps rollback.
- `apps/web/`: Next.js + TypeScript + Tailwind dashboard with Patient, Doctor, Seller, and Admin/MLOps views, SVG SHAP & elasticity charts, counterfactual sliders, policy replay, dark/light mode, and `en`/`hi`/`kn`/`ur` i18n.
- `apps/mobile-pwa/`: Offline-first PWA (`manifest.webmanifest`, `sw.js`, Web Speech parser, offline sync queue, `en`/`hi`/`kn`/`ur` locale JSONs).

## [0.8.0] - Phase 8 (PriceMind Business Engine, A/B CUPED, Shadow Mode, MARL & Fairness)
### Added
- `pricemind.business.guardrails`: `PriceGuardrailEngine` (Indian MRP cap, margin/brand floors, cooldown lock, daily delta cap, human approval flag) and `compute_expiry_markdown_price`.
- `pricemind.business.ab_testing`: Sample-size power calculator, `apply_cuped` variance reduction, and sequential O'Brien-Fleming A/B evaluation with guardrail auto-stop (`STOP_GUARDRAIL_BREACH`).
- `pricemind.business.workflow`: `ShadowModeRunner` and `PriceApprovalQueue` (submit/approve/reject overrides).
- `pricemind.fairness.audit`: Robust MAD competitor-feed anomaly detector, signed-driver `explain_price_decision`, and `audit_pricing_proxy_fairness`.
- `pricemind.models.marl`: Repeated logit-Bertrand duopoly Q-learning simulation (`simulate_competing_sellers`) measuring price wars and Calvano's `collusion_risk_index`.

## [0.7.0] - Phase 7 (PriceMind Bandits, Constrained SB3 RL, Offline RL & OPE)
### Added
- `pricemind.models.reward`: Multi-objective pricing reward (`profit + LTV - churn - fairness - stockout`) with `# TODO(umar):` hook (`USE_REFERENCE_REWARDS`).
- `pricemind.simulator.constrained_env`: `ConstrainedPricingEnv` action-projection wrapper enforcing margin floor, max daily delta, and MRP cap (`0.0%` violation rate), plus `DiscretePricingEnvWrapper`.
- `pricemind.models.bandits`: `LinUCBBanditPolicy` and `LinearThompsonSamplingPolicy` with exploration propensity logging.
- `pricemind.models.rl_agents`: Stable-Baselines3 `PPO`, `SAC`, and `DQN` trainers & constrained evaluation adapters.
- `pricemind.models.offline_rl`: Pure-offline PyTorch `CQLPricingPolicy` and `IQLPricingPolicy` trained from `LoggedTransitionBatch`.
- `pricemind.models.ope`: `IPS`, `SNIPS`, and cross-fitted `DoublyRobust` off-policy evaluators with 95% bootstrap CIs and Kish ESS.
- `pricemind.models.train_rl` + `configs/rl.yaml`: Reproducible CLI (`make train-pricemind-rl`) logging to MLflow and exporting `data/artifacts/pricemind/rl_benchmark.json`.

## [0.6.0] - Phase 6 (PriceMind Calibrated Simulator, Baselines & Quantile Demand Forecasting)
### Added
- `pricemind.simulator.market_env`: Gymnasium `DynamicPricingMarketEnv` modeling iso-elastic demand, reactive competitors, Diwali/weekend seasonality, delivery-delay cart abandonment, stockouts, and Indian MRP caps.
- `pricemind.simulator.calibration_check`: Empirical validation comparing simulator elasticity, seasonal lift, and funnel abandonment against M5, Olist, and Retailrocket fixtures, with explicit non-realistic assumption disclosures.
- `pricemind.features.pricing_features`: Non-discriminatory pricing feature builder with `PROHIBITED_PRICING_ATTRIBUTES` gate and `# TODO(umar):` hook.
- `pricemind.models.baselines`: `FixedPricePolicy`, `RuleBasedPolicy`, `CostPlusPolicy`, `CompetitorMatchPolicy`, and `ForecastOptimizerPolicy`.
- `pricemind.models.demand`: `LightGBMQuantileForecaster` and PyTorch `NBeatsQuantileNet` (`p10`, `p50`, `p90`) with pinball loss and 80% interval coverage evaluation.
- `pricemind.models.train_baselines`: Reproducible CLI (`make train-pricemind`) logging metrics to MLflow and exporting `data/artifacts/pricemind/baselines_benchmark.json`.

## [0.5.0] - Phase 5 (Explainable AI Suite, Actionable Counterfactuals & Citation Guardrails)
### Added
- `platform_core.explain.attributions`: Local & global SHAP (`TreeExplainer` / `KernelExplainer`), LIME (`LimeTabularExplainer`), and Captum `IntegratedGradients` returning unified `LocalExplanation` / `GlobalImportance` DTOs.
- `platform_core.explain.counterfactuals`: DiCE (`dice_ml`) counterfactual generator constrained strictly to `actionable_features` and `permitted_ranges` with immutability verification (`immutable_respected`).
- `platform_core.explain.faithfulness`: Perturbation deletion & insertion AUC faithfulness evaluator (`compute_faithfulness_curves`) enforced in CI.
- `vitalsense.explain.nlg`: Dual-view patient vs clinician explanation generator (`explain_prediction`), optional local Ollama adapter, and strict numeric citation guardrail (`validate_explanation_citations`).

## [0.4.0] - Phase 4 (VitalSense Deep Multi-Task, Survival, Time-Series & Conformal Deferral)
### Added
- `vitalsense.data.vitals_simulator`: Synthetic 7-channel longitudinal vitals simulator with diurnal noise, sensor drift, MCAR/MNAR missingness, Pandera validation, and masked sequence tensor builder.
- `vitalsense.models.deep`: `FTTransformerEncoder` (tabular), `VitalsSequenceEncoder` (1D-CNN + GRU), `MultiTaskRiskNet` (joint Diabetes/HTN/CVD/CKD), and `# TODO(umar):` `compute_multitask_loss`.
- `vitalsense.models.survival`: `LinearCoxBaseline`, `DeepSurvNet`, Harrell's `concordance_index`, and `# TODO(umar):` `cox_partial_likelihood_loss`.
- `vitalsense.models.uncertainty`: `mc_dropout_predict`, `DeepEnsemblePredictor`, and `SplitConformalClassifier` outputting `"Low confidence — refer to clinician"` on ambiguous/uncertain cases.
- `vitalsense.models.train_deep` + `configs/deep.yaml`: CPU-first deep smoke training & MLflow logging (`make train-vitalsense-deep`).

## [0.3.0] - Phase 3 (VitalSense Tabular Baselines, Calibration & Honest Evaluation)
### Added
- `platform_core.explain.calibration`: `compute_calibration_metrics` (Brier score, ECE, MCE, reliability bins) and `ProbabilityCalibrator` (Platt scaling & Isotonic Regression).
- `vitalsense.evaluation`: `patient_level_split`, `temporal_split`, `external_cohort_split`, `add_age_bands`, and `evaluate_subgroups` (sensitivity, specificity, AUROC, Brier, and subgroup disparity gaps).
- `vitalsense.features.clinical`: PIMA zero-to-NaN normalization and `# TODO(umar):` clinical feature engineering hook.
- `vitalsense.models.imputation`: Leakage-free `median`, `median_indicator`, and `mice` (`IterativeImputer`) pipelines and benchmark comparator.
- `vitalsense.models.tabular` & `train_baselines.py`: Logistic Regression, XGBoost, LightGBM, and CatBoost baselines logged to MLflow with Hydra config (`configs/baselines.yaml`) and CSV/JSON benchmark export.

## [0.2.0] - Phase 2 (`platform-core` Infrastructure)
### Added
- `platform_core.training`: Deterministic `set_global_seed`, Hydra YAML config composition (`load_hydra_config`, `TrainingConfig`), `SklearnTrainer`, `EarlyStoppingCallback`, and `HistoryCallback`.
- `platform_core.registry`: `MLflowRegistryClient` supporting experiment/metric logging, model registration, `@champion`/`@staging` alias management, and instant `rollback_alias`.
- `platform_core.feature_store` & `platform-core/feature_repo/`: `DuckDBFeatureStore` (Parquet persistence, AS-OF point-in-time historical joins preventing future leakage, online latest lookup) + Feast OSS `feature_store.yaml` and entity/view definitions.
- DVC initialized with default `local_remote` (`../.dvc_local_remote`).
- `platform_core.serving`: FastAPI `create_base_app` (`/health`, `/ready`), `PyJWT` + RBAC role enforcement (`patient`, `doctor`, `admin`, `seller`, `analyst`), `InMemoryTTLCache` + `RedisCacheBackend`, and `batch_items`.
- `platform_core.privacy`: `scrub_pii_text` (email, phone, Aadhaar-style, PAN), `pseudonymize_columns`, and `check_k_anonymity`.
- End-to-end Phase 2 integration smoke test (`test_phase2_end_to_end.py`).

## [0.1.0] - Phase 1 (Monorepo Skeleton, Tooling, CI, Data Contracts & Datasets)
### Added
- Monorepo layout (`platform-core`, `products/vitalsense`, `products/pricemind`, `bridge/lab-demand-pricing`, `apps/`, `infra/`, `docs/`, `notebooks/`).
- Archived original 2021 projects under `legacy/` via `git mv`.
- `uv` workspace pinned to Python 3.12 with `ruff`, `black`, `mypy`, `pytest`, `pytest-cov` (>= 80% coverage gate), and `.pre-commit-config.yaml`.
- `platform_core.data_contracts`: Pydantic v2 DTOs (`VitalReading`, `ClinicalAssessmentRequest`, `PricingContextEvent`, `PriceRecommendation`, `LabSlotPricingRequest`) and Pandera schemas (`PIMA_DIABETES_SCHEMA`, `HEART_DISEASE_SCHEMA`, `CKD_SCHEMA`, `STROKE_SCHEMA`, `VITALS_TIMESERIES_SCHEMA`, `OLIST_ORDER_ITEM_SCHEMA`, `M5_DEMAND_SCHEMA`, `RETAILROCKET_EVENT_SCHEMA`, `MARKET_TRAJECTORY_SCHEMA`, `LAB_SLOT_PRICING_SCHEMA`), plus prohibited-column guards.
- `vitalsense.data`: Legacy dataset audit/normalizer (`audit.py`), UCI Cleveland downloader, deterministic Synthea Indian-style cohort generator (`configs/synthea_indian_cohort.json`), and PhysioNet MIMIC stub (`download.py`).
- `pricemind.data`: Kaggle dataset downloader (credential-gated) and deterministic schema-calibrated synthetic fixtures for Olist, M5, and Retailrocket.
- Gebru et al. datasheets in `docs/datasheets/` and initial ADRs in `docs/DECISIONS.md`.
- `infra/docker-compose.yml` (PostgreSQL 16, Redis 7, MLflow 2.17.2) and `.github/workflows/ci.yml`.
