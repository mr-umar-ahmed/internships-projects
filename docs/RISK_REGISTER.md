# Risk Register & Failure-Mode and Effects Analysis (FMEA)

> **Scope:** Cross-platform engineering & Responsible AI risk register covering **VitalSense**, **PriceMind**, and **Lab-Demand-Pricing**. Severity (S), Occurrence (O), and Detection difficulty (D) are rated `1` (low) to `5` (critical); **RPN** = `S * O * D`.

---

## 1. FMEA Table

| ID | System | Failure Mode | Potential Effect | S | O | D | RPN | Implemented Mitigation & Verification |
| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **FMEA-01** | VitalSense | False-negative prediction during acute crisis (e.g., severe hypoxia / hypoglycemia despite low chronic ML score) | Missed urgent clinical referral if model output trusted blindly | 5 | 2 | 2 | 20 | Deterministic acute vital-sign override rules in `evaluate_triage()` + conservative thresholds + red-team check `acute_vitals_override_low_ml_prob` |
| **FMEA-02** | VitalSense | Silent confident misprediction on sparse/missing or NaN vitals | Misleading routine reassurance to user | 5 | 2 | 1 | 10 | `allow_inf_nan=False` in `VitalReading`; API router forces `defer_to_clinician=True` when core vitals missing (`api_missing_vitals_defer_true`) |
| **FMEA-03** | VitalSense | Demographic or regional subgroup disparity (Equalized Odds / TPR gap) | Higher false-negative rate for underrepresented rural/age cohorts | 4 | 3 | 2 | 24 | Fairlearn `MetricFrame` subgroup audits + `ThresholdOptimizer(constraints="equalized_odds")` post-processing (`vitalsense/evaluation/fairness.py`) |
| **FMEA-04** | VitalSense | Centralization or gradient memorization leaking patient clinical records | Privacy breach / DPDP Act non-compliance | 5 | 2 | 2 | 20 | Flower multi-hospital federated isolation + Opacus RDP `PrivacyEngine` with cumulative `epsilon` budget tracking + `scrub_pii_text()` & k-anonymity gate |
| **FMEA-05** | VitalSense | Hallucinated medical explanations from generative prose | Clinician/patient misled by fabricated facts not grounded in model | 4 | 2 | 2 | 16 | Template-grounded explanation contract + citation check verifying numbers match SHAP/counterfactual outputs + `TEST` faithfulness deletion/insertion curves |
| **FMEA-06** | PriceMind | Poisoned / corrupted competitor scrape (`Rs 1` or `Rs 999,999`) | RL agent crashes prices below cost or jumps toward legal limit | 4 | 3 | 1 | 12 | Bounds `(0, 3*MRP]` + robust MAD z-score outlier filter (`detect_competitor_price_anomaly`) + `PriceGuardrailEngine` hard floor/MRP cap |
| **FMEA-07** | PriceMind | Proxy price discrimination via geography (`pincode`) or protected traits | Unfair pricing & regulatory exposure | 5 | 2 | 1 | 10 | `PROHIBITED_PRICING_ATTRIBUTES` schema rejection + Fairlearn `audit_pricemind_fairlearn_parity` + Lab bridge hard ban on clinical/urgency factors |
| **FMEA-08** | PriceMind | Unconstrained online RL exploration or multi-agent collusion / price wars | Margin destruction, brand damage, or supra-competitive price lock | 4 | 3 | 2 | 24 | Pure-offline CQL/IQL + Doubly Robust OPE CI gate + `ConstrainedPricingEnv` projection + human approval queue (`>10%` move) + MARL Calvano collusion audit |
| **FMEA-09** | Platform | Unauthenticated access or missing audit trail on sensitive endpoints | Unauthorized data access or non-compliant erasure failure | 5 | 2 | 1 | 10 | Role-based JWT (`Role.PATIENT/DOCTOR/SELLER/ADMIN`), production `JWT_SECRET_KEY` check, SQL `AuditLogEntry`, DPDP `DELETE /consent/{id}` |

---

## 2. Residual Risks & Operational Sign-off Rules

1. **Public/Synthetic Data Boundary:** No clinical metric guarantees generalization to real Indian hospital EHR distributions until prospective local validation with IRB oversight is completed.
2. **DP Utility Tradeoff:** Smaller `epsilon` (`< 3.0`) on small hospital partitions degrades AUROC noticeably compared to centralized non-private training; operators must inspect `utility_auc_delta_dp_vs_centralized` before deployment.
3. **Human-in-the-Loop Mandatory:** VitalSense clinician overrides (`/doctor/override`) and PriceMind large-move approvals (`/approvals`) remain mandatory before real-world external execution.
