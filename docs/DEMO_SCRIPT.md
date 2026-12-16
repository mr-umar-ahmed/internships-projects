# Platform Demo Video Script (3–4 Minutes)

> Target audience: ML Engineering / Full-Stack hiring managers & technical interviewers.

## 0:00–0:40 — Problem & Monorepo Overview
- **Screen:** Repo root + `README.md` Mermaid diagram + terminal running `make demo`.
- **Narration:** *"I upgraded two 2021-era ML projects—a healthcare assistant and an RL pricing engine—into a shared monorepo (`platform-core`, `vitalsense`, `pricemind`, and a diagnostic lab bridge). Everything runs locally on CPU with strict data contracts, reproducible training, and full CI quality gates."*

## 0:40–1:40 — VitalSense: Clinical Safety, Uncertainty, XAI & Federated DP
- **Screen:** Next.js dashboard (`apps/web`) Patient & Doctor tabs (`en` -> `hi`/`ur`), adjusting vitals sliders & inspecting SHAP force bars and conformal deferral.
- **Narration:** *"VitalSense is explicitly not a medical device—all models train on public and synthetic cohorts. Instead of outputting blind probabilities, it uses calibrated conformal prediction to defer borderline patients (`defer_to_clinician=True`), pairs counterfactuals constrained to actionable features, runs 4-hospital Flower FedAvg with Opacus Rényi-DP accounting, and proves equalized-odds mitigation via Fairlearn."*

## 1:40–2:40 — PriceMind & Lab Bridge: Constrained RL, OPE & Zero Proxy Bias
- **Screen:** Next.js Seller tab showing Price Elasticity Chart, Policy Replay scrubber, and `bridge/lab-demand-pricing` CLI output from `make demo`.
- **Narration:** *"PriceMind grounds a Gymnasium simulator against M5, Olist, and Retailrocket fixtures, validates offline CQL and IQL policies with Doubly Robust off-policy evaluation before touching users, enforces Indian MRP caps with zero constraint violations, and uses Fairlearn to block pincode proxy pricing. The lab bridge applies slot and reagent-expiry discounts while rejecting clinical urgency fields at the Pydantic boundary."*

## 2:40–3:20 — MLOps Observability, Drift Banner & Chaos Resilience
- **Screen:** Next.js MLOps tab toggling drift simulation (`MODEL DEGRADED` amber banner), rollback button, and terminal showing `/metrics` + `pytest --cov` (`93%+`).
- **Narration:** *"FastAPI exposes OpenTelemetry traces, Prometheus latency/drift gauges, and Evidently drift checks that trigger an automatic degraded-model banner and one-click MLflow rollback—backed by INT8 ONNX CPU serving and chaos tests verifying `/ready` returns 503 during DB or model-server outages."*
