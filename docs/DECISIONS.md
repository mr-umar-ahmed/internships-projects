# Architecture Decision Records (`DECISIONS.md`)

Plain-language explanations of every major engineering decision so you can defend each trade-off in technical interviews.

---

## ADR-001: Monorepo with `uv` Workspaces & Shared `platform-core`
- **Problem:** Two separate 2021 projects (`SmartHealthcareAssistant` and `Dynamic-Pricing-master`) duplicated scripts, lacked dependency locking, and had zero shared infrastructure for validation, experiment tracking, or serving.
- **Options:**
  1. Keep two separate repositories with copy-pasted utilities.
  2. One monorepo using `uv` workspaces (`platform-core`, `vitalsense`, `pricemind`, `lab-demand-pricing`).
- **Choice:** Option 2 — single `uv` workspace monorepo.
- **Why:** Shared ML platform infrastructure (data contracts, MLflow wrappers, FastAPI auth/serving, SHAP/calibration, observability) is built and tested once, while product code stays cleanly isolated by package boundaries. `uv` resolves all local editable packages in seconds with deterministic lockfiles and zero paid tooling.

## ADR-002: Pin Python 3.12 (`>=3.12,<3.13`) Instead of Python 3.14
- **Problem:** The host machine defaults to Python 3.14.6, where several ML C-extension libraries (`torch`, `lightgbm`, `shap`, `opacus`, `flwr`, `stable-baselines3`) frequently lack prebuilt binary wheels.
- **Options:**
  1. Attempt source builds on Python 3.14 (slow, fragile on Windows).
  2. Pin `.python-version` to `3.12` via `uv` and match CI to Python `3.12`.
- **Choice:** Option 2 — pin Python `3.12`.
- **Why:** Guarantees fast, reproducible wheel installation on both Windows laptops and Linux GitHub Actions runners without C++ compiler headaches.

## ADR-003: Archive Legacy Code Under `legacy/` Instead of Deleting
- **Problem:** The original 2021 scripts contained serious bugs (Flask ignoring `.pkl` models, pre-split median imputation leakage, price-independent demand function), yet deleting them erases historical context.
- **Options:**
  1. Delete `SmartHealthcareAssistant` and `Dynamic-Pricing-master`.
  2. Move them cleanly into `legacy/` using `git mv` and exclude `legacy/` from linters/tests.
- **Choice:** Option 2 — preserve under `legacy/`.
- **Why:** Preserves git history and gives recruiters/interviewers a transparent before-and-after comparison of the flaws we fixed.

## ADR-004: Enforce Both Pydantic v2 (Row DTOs) and Pandera (DataFrames)
- **Problem:** Legacy scripts failed silently on column typos (`'sex '`), mixed units, and invalid cross-dataset zero-padding (`merged_health_data.csv`).
- **Options:**
  1. Ad-hoc `assert` statements inside training scripts.
  2. Pydantic v2 for API/event payloads + Pandera for tabular/time-series DataFrames.
- **Choice:** Option 2 — dual contract layer in `platform-core/data_contracts`.
- **Why:** APIs speak JSON rows (Pydantic gives strict type coercion, `extra="forbid"`, and cross-field rules like `systolic > diastolic` and `price <= mrp_cap`), while ML pipelines speak DataFrames (Pandera validates whole columns lazily and reports every failing check cleanly).

## ADR-005: Hard Ethical Exclusion Gates in Data Contracts
- **Problem:** Dynamic pricing can accidentally discriminate via protected attributes or geographic proxies (`pincode`), and healthcare lab pricing must never exploit patient sickness or urgency.
- **Options:**
  1. Rely on developer discipline during feature engineering.
  2. Enforce `reject_prohibited_columns()` and `extra="forbid"` directly inside `platform_core.data_contracts`.
- **Choice:** Option 2 — contract-level enforcement tested in CI.
- **Why:** Making unethical features unrepresentable at the schema boundary prevents accidental policy leaks before a model is ever trained.

## ADR-006: Synthetic Schema-Matched Fixtures Alongside Open/Kaggle Downloaders
- **Problem:** CI runners and new contributors cloning the repo rarely have `~/.kaggle/kaggle.json` or PhysioNet MIMIC credentials ready.
- **Options:**
  1. Fail tests if Kaggle/PhysioNet files are missing.
  2. Provide real downloaders + explicit credential gates for Kaggle/MIMIC, paired with deterministic schema-identical synthetic fixtures for CI and offline laptop dev.
- **Choice:** Option 2 — honest downloaders + deterministic synthetic fixtures.
- **Why:** Anyone can clone and run `make test` in seconds, while real datasets plug into the exact same Pandera contracts when downloaded locally.

---

## ADR-007: DuckDB + Parquet + Feast OSS for Point-in-Time Feature Store
- **Problem:** Training pipelines frequently leak future measurements (e.g., vitals recorded *after* a diagnosis timestamp) when joining tables carelessly.
- **Options:**
  1. Manual `pandas.merge` in each script (error-prone, slow on large tables).
  2. Hosted cloud feature store (violates free/local laptop rule).
  3. Local DuckDB + Parquet engine with strict `feature_ts <= entity_ts` AS-OF joins, paired with Feast OSS definitions (`platform-core/feature_repo`).
- **Choice:** Option 3 — DuckDB + Parquet + Feast OSS.
- **Why:** Runs embedded in Python with zero daemon setup, enforces SQL identifier validation, prevents future leakage by construction, and maps cleanly to Feast's entity/feature-view model.

## ADR-008: MLflow 2.x Model Aliases (`@champion`, `@staging`) for Promotion & Rollback
- **Problem:** Hardcoding `.pkl` filenames inside serving apps makes version tracking and instant rollbacks impossible.
- **Options:**
  1. Legacy MLflow Model Stages (deprecated in MLflow 2.9+).
  2. MLflow Model Registry Aliases (`@champion`, `@staging`) backed by local SQLite/file store or Docker MLflow.
- **Choice:** Option 2 — MLflow Model Aliases via `MLflowRegistryClient`.
- **Why:** Serving loads `models:/<name>@champion` cleanly, and rolling back to a previous known-good version is a single metadata update (`rollback_alias`).

## ADR-009: DVC with Local Remote (`.dvc_local_remote`)
- **Problem:** Committing large CSVs or model binaries bloats Git history (as seen in `legacy/`).
- **Options:**
  1. Commit raw data directly to Git.
  2. Use DVC configured with a local remote directory (`.dvc_local_remote/`).
- **Choice:** Option 2 — DVC with local remote.
- **Why:** Keeps Git lightweight while giving reproducible dataset version hashes and a one-line remote switch if cloud object storage is ever added later.

## ADR-010: FastAPI Serving Base with JWT RBAC & In-Memory Cache Fallback
- **Problem:** Both VitalSense (patient/doctor/admin) and PriceMind (seller/analyst/admin) need strict role separation, Redis caching, and health/readiness probes without forcing contributors to run Redis just to execute unit tests.
- **Options:**
  1. Require live Redis and hardcode dev JWT secrets.
  2. Read `JWT_SECRET_KEY` strictly from environment (`AuthConfig.from_env`) and provide a `CacheBackend` protocol with both `RedisCacheBackend` and `InMemoryTTLCache`.
- **Choice:** Option 2 — environment-driven JWT RBAC + pluggable cache backend.
- **Why:** Zero hardcoded secrets in repo, enforced `401`/`403` boundaries, and instant testability on any laptop.

## ADR-011: Built-In PII Scrubbing & `k`-Anonymity Verification
- **Problem:** Clinical notes and patient extracts can accidentally retain emails, phone numbers, Aadhaar/PAN IDs, or uniquely identifiable demographic combinations.
- **Options:**
  1. Ad-hoc string stripping per endpoint.
  2. Shared `platform_core.privacy` module (`scrub_pii_text`, `pseudonymize_columns`, `check_k_anonymity`).
- **Choice:** Option 2 — shared privacy utilities tested in CI.
- **Why:** Centralizes de-identification and lets pipelines assert `k >= 5` equivalence classes before exporting research cohorts.

---

## ADR-012: Leakage-Free Splits (`patient_level_split`, `temporal_split`, `external_cohort_split`)
- **Problem:** Legacy `train_model.py` imputed medians before splitting and ignored patient grouping, yielding artificially inflated accuracy.
- **Options:**
  1. Standard row-level `train_test_split` with pre-split preprocessing.
  2. Strict patient-grouped (`GroupShuffleSplit`), chronological (`temporal_split`), and cross-cohort (`external_cohort_split`) splitters, with imputers and calibrators fitted exclusively on `train_df` / `cal_df`.
- **Choice:** Option 2 — dedicated `vitalsense.evaluation.splits` module enforced in tests.
- **Why:** Prevents multi-visit patient leakage, future-to-past temporal leakage, and preprocessing leakage.

## ADR-013: Held-Out Calibration Split with Platt Scaling & Isotonic Regression
- **Problem:** Raw tree models (XGBoost/LightGBM/CatBoost) often produce miscalibrated probabilities, which is dangerous when clinical triage relies on risk thresholds.
- **Options:**
  1. Use raw `predict_proba()` directly.
  2. Fit `ProbabilityCalibrator` (Platt or Isotonic) on a separate calibration split and report Brier score, ECE, and reliability curves before and after calibration.
- **Choice:** Option 2 — `platform_core.explain.calibration`.
- **Why:** Separating calibration data from training and test splits avoids overfitting the probability calibration while quantifying trust via ECE and Brier scores.

## ADR-014: `# TODO(umar):` Feature Engineering Hook with `USE_REFERENCE_FEATURES` Flag
- **Problem:** You want to author core clinical feature engineering yourself without breaking CI smoke checks while building the platform.
- **Options:**
  1. Leave an unimplemented function that fails tests.
  2. Provide a typed `# TODO(umar):` block inside `vitalsense/features/clinical.py` alongside a `USE_REFERENCE_FEATURES=1` baseline toggle.
- **Choice:** Option 2 — typed hook + reference toggle.
- **Why:** Keeps CI green while allowing you to set `USE_REFERENCE_FEATURES=0` and test your own clinical ratios and interactions directly.

---

## ADR-015: CPU-First PyTorch Wheel Index & Dual Missingness Mask Encoding
- **Problem:** Standard PyPI PyTorch installs multi-GB CUDA dependencies unsuitable for CPU-first laptops/CI, and deep neural networks fail on `NaN` vitals measurements.
- **Options:**
  1. Require GPU CUDA wheels and drop incomplete patients.
  2. Configure an explicit `pytorch-cpu` `uv` index (`~108 MB` wheel) and encode vitals as `(N, T, 2*C)` tensors pairing standardized values with binary missingness mask channels.
- **Choice:** Option 2 — CPU wheel index + explicit observed-mask encoding.
- **Why:** Keeps installation lightweight for any contributor while letting `VitalsSequenceEncoder` distinguish "measured low value" from "missing wearable sync".

## ADR-016: Split Conformal Prediction + Uncertainty Threshold for Safe Clinical Deferral
- **Problem:** Softmax/sigmoid probabilities alone can still guess confidently on ambiguous or high-epistemic-uncertainty patients.
- **Options:**
  1. Always return binary high/low risk at `0.5`.
  2. Combine MC-Dropout + deep ensemble disagreement with Split Conformal Prediction calibrated on a held-out calibration split, deferring to a clinician whenever the prediction set is `{0, 1}`/`{}` or `std > threshold`.
- **Choice:** Option 2 — conformal prediction + uncertainty deferral (`"Low confidence — refer to clinician"`).
- **Why:** Provides finite-sample distribution-free coverage guarantees (`1 - alpha`) and aligns with clinical safety-first escalation.

## ADR-017: Native PyTorch DeepSurv & Harrell's C-Index Without Heavy Survival C-Extensions
- **Problem:** Some survival packages rely on legacy C/Fortran compilation or conflict with Python 3.12 / NumPy 2.2 wheels on Windows.
- **Options:**
  1. Force source compilation of external survival libraries.
  2. Implement `LinearCoxBaseline`, `DeepSurvNet`, `# TODO(umar):` `cox_partial_likelihood_loss`, and Harrell's `concordance_index` cleanly in PyTorch + NumPy.
- **Choice:** Option 2 — pure PyTorch/NumPy survival suite.
- **Why:** Zero build toolchain issues on Windows/Linux and gives full transparency into the Cox partial log-likelihood math.

---

## ADR-018: Multi-Method XAI Suite (SHAP, LIME, Integrated Gradients) with Deletion/Insertion Faithfulness in CI
- **Problem:** A single explanation method can silently produce unfaithful rankings when models or feature scales change.
- **Options:**
  1. Generate SHAP plots manually in notebooks only.
  2. Standardize SHAP (Tree + Kernel), LIME, and Captum Integrated Gradients behind typed schemas (`LocalExplanation`) and enforce deletion/insertion faithfulness curve checks inside CI.
- **Choice:** Option 2 — unified XAI contracts + CI faithfulness gate.
- **Why:** Deletion/insertion AUC curves verify that the top-attributed features genuinely drive model predictions better than random feature ordering.

## ADR-019: Actionable-Only Counterfactuals via DiCE (`features_to_vary` + Immutable Checks)
- **Problem:** Unconstrained counterfactual search often suggests impossible changes (e.g. "become 20 years younger" or "change biological sex").
- **Options:**
  1. Unconstrained counterfactual search.
  2. Constrain DiCE strictly to `actionable_features` within physiological `permitted_ranges`, and explicitly assert `immutable_respected=True`.
- **Choice:** Option 2 — constrained DiCE + immutability assertion.
- **Why:** Patients and clinicians only receive realistic, actionable what-if scenarios.

## ADR-020: Dual-View Clinical NLG Protected by Numeric Citation Guardrails
- **Problem:** Local LLMs (e.g., Ollama) can hallucinate medical claims or invent risk percentages not produced by the underlying model.
- **Options:**
  1. Allow raw LLM text directly in the UI.
  2. Default to deterministic rule-based patient/clinician templates, and gate optional local Ollama outputs through `validate_explanation_citations()` (blocking any text containing ungrounded numbers).
- **Choice:** Option 2 — deterministic templates + optional Ollama behind strict citation validation.
- **Why:** Eliminates numeric hallucinations by construction while preserving zero-cost local LLM enhancement when Ollama is running.

---

## ADR-021: Calibrated Gymnasium Market Simulator (`DynamicPricingMarketEnv`) Replacing Price-Independent Script
- **Problem:** Legacy `real_time_pricing.py` used a demand function independent of price (`100 - 0.5*t`), never decayed epsilon, ignored competitor prices, and had no inventory/MRP constraints.
- **Options:**
  1. Train RL directly on historical static prices without counterfactual demand response.
  2. Build a `gymnasium.Env` market simulator with iso-elastic category demand, reactive competitors, Diwali/weekend seasonality, delivery-delay cart abandonment, stockouts, and empirical calibration checks against Olist/M5/Retailrocket.
- **Choice:** Option 2 — calibrated `DynamicPricingMarketEnv` + `SimulatorValidationReport`.
- **Why:** Passes Gymnasium's `check_env`, enforces real price-volume elasticity ($\epsilon < 0$) and Indian MRP caps, and explicitly documents simplifying assumptions before RL training.

## ADR-022: Five Non-RL Baselines Before Bandits or Deep RL
- **Problem:** Jumping straight to PPO/SAC without strong baselines hides whether RL actually adds incremental margin.
- **Options:**
  1. Compare RL only against random prices.
  2. Benchmark Fixed, Rule-Based, Cost-Plus, Competitor-Match, and Forecast+Optimizer policies on the exact same environment seeds.
- **Choice:** Option 2 — 5-baseline benchmark harness.
- **Why:** Establishes a defensible business baseline (`ForecastOptimizerPolicy`) that Phase 7 RL agents must beat under constrained off-policy evaluation.

## ADR-023: Probabilistic Quantile Demand Forecasting (LightGBM Quantile + PyTorch N-BEATS)
- **Problem:** Point demand forecasts hide stockout and clearance tail risk.
- **Options:**
  1. Point-estimate MSE regression only.
  2. Predict `(p10, p50, p90)` quantiles with LightGBM pinball objectives and a residual N-BEATS PyTorch network, enforcing monotonic quantile ordering (`q10 <= q50 <= q90`).
- **Choice:** Option 2 — dual quantile demand forecasters.
- **Why:** Gives both fast tabular quantile baselines and deep residual intervals with measurable 80% prediction coverage.

---

## ADR-024: Hard Action Projection (`ConstrainedPricingEnv`) Guaranteeing 0% Constraint Violations
- **Problem:** Unconstrained RL exploration can quote prices below margin floor, above legal Indian MRP caps, or swing wildly day-to-day.
- **Options:**
  1. Soft reward penalties only (still violates limits during exploration).
  2. Wrap the environment in `ConstrainedPricingEnv`, projecting every action onto the intersection of margin floor, max daily delta, and MRP cap before stepping the market.
- **Choice:** Option 2 — hard action projection + shaped reward hook (`# TODO(umar):`).
- **Why:** Ensures 0.0% business/legal constraint violations both during training and inference.

## ADR-025: Native PyTorch CQL & IQL Instead of Heavy Offline RL Frameworks
- **Problem:** External offline RL libraries often enforce restrictive legacy `gym`/`numpy<2` pins incompatible with Python 3.12 and `gymnasium==1.4`.
- **Options:**
  1. Downgrade workspace packages for external offline RL wrappers.
  2. Implement clean PyTorch Conservative Q-Learning (`CQLPricingPolicy`) and Implicit Q-Learning (`IQLPricingPolicy`) trained strictly on logged transitions.
- **Choice:** Option 2 — native PyTorch CQL + IQL alongside Stable-Baselines3 PPO/SAC/DQN.
- **Why:** Keeps dependencies conflict-free and makes conservative regularization and expectile backups transparent to inspect.

## ADR-026: Off-Policy Evaluation (IPS, SNIPS, Doubly Robust) with 95% Bootstrap CIs
- **Problem:** Reporting a single OPE point estimate hides high variance when importance weights diverge or effective sample size (ESS) is small.
- **Options:**
  1. Report raw IPS point estimates only.
  2. Report clipped IPS, Self-Normalized IPS (SNIPS), and cross-fitted Doubly Robust (DR) estimators alongside 95% bootstrap confidence intervals and Kish ESS.
- **Choice:** Option 2 — multi-estimator OPE with bootstrap CIs and ESS.
- **Why:** Prevents deploying an offline RL policy whose apparent lift is an artifact of importance-weight variance.

---

## ADR-027: Sequential A/B Testing with CUPED & Safety Guardrail Auto-Stop
- **Problem:** Naive A/B tests either peek repeatedly (inflating false positives) or run overly long due to noisy user revenue variance.
- **Options:**
  1. Fixed-horizon t-test without variance reduction or automated guardrails.
  2. Pair CUPED pre-period covariate adjustment with O'Brien-Fleming sequential z-boundaries and automatic `STOP_GUARDRAIL_BREACH` triggers on cart-abandonment spikes.
- **Choice:** Option 2 — CUPED + sequential boundary + guardrail auto-stop (`pricemind.business.ab_testing`).
- **Why:** Cuts variance >50% when pre-period correlation exists while halting harmful pricing policies immediately.

## ADR-028: Defense-in-Depth Pricing Safety (MRP Guardrails, Anomaly Screen, Shadow Mode & Approvals)
- **Problem:** Even well-trained RL policies can misbehave on corrupted competitor scrapes or make sudden brand-damaging price jumps.
- **Options:**
  1. Serve raw model actions directly to production users.
  2. Gate every quote through MAD competitor anomaly screening, `PriceGuardrailEngine` (Indian MRP cap, margin/brand floors, cooldowns), `ShadowModeRunner`, and `PriceApprovalQueue` for >10% moves.
- **Choice:** Option 2 — layered guardrails + shadow mode + human approval queue.
- **Why:** Matches real e-commerce pricing platform controls where models propose prices inside deterministic safety envelopes.

## ADR-029: Repeated Duopoly MARL Diagnostics for Price Wars & Tacit Collusion
- **Problem:** Independent RL pricing agents interacting in the same marketplace can trigger destructive price wars or learn supra-competitive tacit collusion.
- **Options:**
  1. Evaluate RL policies in single-agent static markets only.
  2. Add `simulate_competing_sellers()` measuring `price_war_rate` and Calvano's `collusion_risk_index` relative to Bertrand-Nash and Monopoly benchmarks.
- **Choice:** Option 2 — explicit two-seller MARL benchmark (`pricemind.models.marl`).
- **Why:** Surfaces multi-agent equilibrium risks before deploying adaptive RL agents into competitive categories.

---

## ADR-030: SQLAlchemy 2.0 + Alembic Migrations Supporting PostgreSQL & Local SQLite Fallback
- **Problem:** Production deployments use PostgreSQL (`infra/docker-compose.yml`), while laptop development without Docker needs immediate DB persistence and testability.
- **Options:**
  1. Require a running PostgreSQL instance for every unit test and local dev session.
  2. Model consent, audit logs, doctor overrides, shadow logs, and approvals in SQLAlchemy 2.0 with Alembic migrations (`0001_initial_tables`) reading `DATABASE_URL` and defaulting to local SQLite.
- **Choice:** Option 2 — dual PostgreSQL/SQLite persistence via SQLAlchemy + Alembic.
- **Why:** Keeps schema migrations identical across environments while eliminating Docker friction during local testing.

## ADR-031: Sensitivity-First Triage, Guideline-Cited Prevention & Mock-Only FHIR/ABDM
- **Problem:** Healthcare screening assistants carry clinical escalation risk and interoperability expectations without actual hospital/ABDM sandbox certification.
- **Options:**
  1. Treat raw model probabilities as final diagnoses and omit interoperability envelopes.
  2. Enforce conservative `routine` / `see_doctor_soon` / `urgent` thresholds, WHO/ICMR-NIN/ADA-cited educational prevention plans, DPDP Act 2023 consent/erasure endpoints, and explicitly labeled FHIR R4 / ABDM mock adapters.
- **Choice:** Option 2 — conservative triage + DPDP endpoints + explicit mock interoperability.
- **Why:** Ensures safe escalation, transparent educational citations, and zero misrepresentation of mock ABDM schemas as live integration.

## ADR-032: Next.js App Router Dashboard + Offline-First PWA (`en`, `hi`, `kn`, `ur`)
- **Problem:** Low-connectivity clinical users need offline vitals queuing and multilingual/voice access, while doctors, sellers, and MLOps teams need interactive XAI and policy controls.
- **Options:**
  1. Server-rendered Jinja templates only (like legacy Flask `app.py`).
  2. Next.js + TypeScript + Tailwind dashboard with 4 role views, SVG SHAP/elasticity/replay visualizations, dark/light WCAG 2.2 AA UI, plus an offline-first PWA (`sw.js`, IndexedDB queue, Web Speech API, `en`/`hi`/`kn`/`ur` i18n with RTL Urdu support).
- **Choice:** Option 2 — Next.js dashboard + offline PWA companion.
- **Why:** Decouples UI cleanly from the FastAPI gateway and directly supports low-bandwidth and multilingual accessibility.

---

## ADR-033: Synchronous In-Process Flower FedAvg + Persistent Opacus RDP Accountant
- **Problem:** Multi-hospital federated learning must partition clinical cohorts non-IID and report honest cumulative $(\varepsilon, \delta)$ privacy budgets without requiring heavy Ray clusters that break on Windows laptops or ephemeral CI runners.
- **Options:**
  1. Launch distributed Ray actors (`flwr[simulation]`) and reset Opacus accountants between communication rounds.
  2. Use Flower's `FedAvg` strategy and `NumPyClient` with persistent local Opacus `PrivacyEngine(accountant="rdp")` instances per hospital (`DPClinicalRiskNet`) so cumulative privacy spend across rounds is exact.
- **Choice:** Option 2 — real Flower `FedAvg` orchestration + persistent Opacus RDP accounting.
- **Why:** Runs deterministically in seconds on CPU in Windows/Linux CI while preserving true multi-round $(\varepsilon, \delta)$ accounting without understating privacy loss.

## ADR-034: Fairlearn Equalized-Odds Post-Processing & PriceMind Proxy Parity Checks
- **Problem:** Healthcare screening models can exhibit unequal sensitivity/false-positive rates across demographic or rural/urban slices, while dynamic pricing risks indirect proxy discrimination (`pincode` tiers).
- **Options:**
  1. Report overall accuracy/AUROC only.
  2. Audit subgroup disparities with Fairlearn `MetricFrame` (`equalized_odds_difference`, `demographic_parity_difference`), mitigate VitalSense disparities via `ThresholdOptimizer(constraints="equalized_odds")`, and enforce PriceMind proxy parity alongside `PROHIBITED_PRICING_ATTRIBUTES`.
- **Choice:** Option 2 — Fairlearn auditing + `ThresholdOptimizer` mitigation + proxy parity gate.
- **Why:** Separates threshold calibration per clinical subgroup without collecting prohibited features during inference, and blocks geographic price discrimination.

## ADR-035: Defense-in-Depth Red-Team Safety, Fail-Safe Missing Vitals & DPDP Compliance
- **Problem:** Adversarial inputs (`NaN`, `DBP > SBP`, missing vitals, raw PII in clinician notes, poisoned competitor scrapes) must never trigger HTTP 500s or dangerously optimistic `"routine"` triage.
- **Options:**
  1. Trust caller JSON ranges and pass empty vitals through default mean imputation.
  2. Reject `NaN`/`Inf` (`allow_inf_nan=False`), force `defer_to_clinician=True` whenever core vitals are missing, validate adversarial inputs in a repeatable red-team suite, and codify controls in `docs/COMPLIANCE.md`, `docs/MODEL_CARDS.md`, and `docs/RISK_REGISTER.md`.
- **Choice:** Option 2 — fail-safe missing-vitals deferral + strict schema bounds + living compliance/FMEA docs.
- **Why:** Ensures clinically conservative fallback behavior under malformed or incomplete telemetry and establishes recruiter/regulator-grade documentation.

---

## ADR-036: Local OpenTelemetry + Prometheus/Grafana + Evidently Model Degradation Banner
- **Problem:** Silent covariate shift or latency regressions degrade both VitalSense and PriceMind without operator visibility, while external SaaS APMs break the zero-paid-cloud requirement.
- **Options:**
  1. Depend on hosted APM SaaS services.
  2. Instrument FastAPI with local OpenTelemetry `InMemorySpanBuffer` traces, `prometheus-client` histograms & drift gauges (`/metrics`), Evidently `DataDriftPreset` detection (`/api/v1/monitoring/drift-check`), Grafana/Prometheus compose profiles, and an automatic `MODEL DEGRADED` Next.js alert banner.
- **Choice:** Option 2 — local OpenTelemetry + Prometheus + Evidently + UI degradation banner.
- **Why:** Runs 100% free locally and automatically flags shifted distributions in both Prometheus alert rules and the web dashboard.

## ADR-037: ONNX Runtime Dynamic INT8 Quantization, Locust SLA Budgets & Chaos Testing
- **Problem:** PyTorch inference latency and resilience under dependency failures (DB down, model server offline, stale feature store) must be verified quantitatively before release.
- **Options:**
  1. Serve unquantized eager PyTorch only and rely solely on happy-path `/health` probes.
  2. Export FP32 + INT8 dynamically quantized ONNX Runtime models (`p50 <= 25ms`, `p95 <= 80ms`), ship `infra/locust/locustfile.py`, and test chaos outages on `/ready` (`HTTP 503` fail-closed) alongside feature staleness SLAs.
- **Choice:** Option 2 — ONNX INT8 export + Locust load script + `/ready` chaos probes.
- **Why:** Validates CPU serving speed, numerical parity, and fail-closed readiness behavior during infrastructure faults.

## ADR-038: Patient-Agnostic Diagnostic Lab Bridge (`bridge/lab-demand-pricing`) for MedX
- **Problem:** Diagnostic clinics need slot load balancing and reagent-expiry waste reduction, yet dynamic pricing linked to patient sickness or clinical urgency is ethically unacceptable.
- **Options:**
  1. Feed VitalSense risk tiers into clinic price multipliers.
  2. Enforce `LabSlotPricingRequest` (`extra="forbid"`) and `PROHIBITED_CLINICAL_PRICING_FIELDS` to allow ONLY slot utilization, bundle size, and reagent days-to-expiry, paired with an offline-first MedX rate-card sync architecture.
- **Choice:** Option 2 — strictly clinical-blind slot/reagent pricing + MedX offline sync contract.
- **Why:** Delivers operational lab efficiency while making health/urgency-based price discrimination structurally impossible (`HTTP 422`).

---

## ADR-039: Script-Populated README Benchmarks & Split Local-Backend / Optional Vercel UI Topology
- **Problem:** Hand-edited README benchmark tables drift quickly or risk unverified claims, while recruiters often want an instant clickable UI alongside the local-first Docker ML backend.
- **Options:**
  1. Manually paste metrics into `README.md` and deploy heavy ML containers to paid cloud hosts.
  2. Auto-render `README.md` tables directly from `scripts/reproduce_results.py` (`make benchmarks`), provide a `< 10` minute `make demo` command (`scripts/run_demo.py`), and keep FastAPI/ML/DB local while optionally previewing only `apps/web` via `apps/web/vercel.json`.
- **Choice:** Option 2 — script-generated README tables + local `make demo` + optional static/Next.js Vercel UI preview.
- **Why:** Guarantees zero fabricated numbers in `README.md`, zero cloud spend, and frictionless recruiter onboarding.

---

## ADR-040: Guided Zero-Jargon Layer, Driver.js Role Tours & Simple/Technical View Toggle
- **Problem:** Non-technical clinicians, patients, and MSME shopkeepers see technical terms (`conformal deferral`, `SHAP`, `ECE`, `MRP`, `OPE`, `epsilon`) with no onboarding context, plain analogies, or transparency into how an inference output was reached.
- **Options:**
  1. Keep only static docs and require users to read the GitHub README before testing the UI.
  2. Add a shared zero-cost React `GuideContext` wrapping `/` + `/workspace` + `/glossary` with role-based onboarding cards, MIT-licensed `driver.js` spotlight tours, hover/click `JargonTooltip` definitions with "Explain like I'm 12", multilingual `EN/HI/KN/UR` guide banners, a `Simple view / Technical view` switch, and an expandable `"What just happened?"` 6-step execution trace panel.
- **Choice:** Option 2 — built-in guided explanation layer (`apps/web/src/components/guide/` + `/glossary`).
- **Why:** Runs zero-cost inside Vercel static/Next.js with no third-party analytics or paid SaaS, preserves exact repo benchmark provenance (`formatMetricInWords`), separates hover from click pinning so desktop and touch tooltips both work reliably, and labels offline browser fallbacks explicitly as `"Browser demo (simulated)"` vs `"Live API"`.
