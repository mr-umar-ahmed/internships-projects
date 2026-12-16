# Compliance & Governance Guide

> **NOT A MEDICAL DEVICE.** VitalSense is an educational and research demonstration platform built strictly on public and synthetic datasets. It must never be used for clinical diagnosis, prognosis, or treatment decisions.

---

## 1. Digital Personal Data Protection (DPDP) Act 2023 Alignment (India)

Although no real patient PII or clinical EHR records are stored in this repository, the VitalSense platform is architected to align with key DPDP Act 2023 principles:

| DPDP Principle | Platform Implementation | Code Reference |
| :--- | :--- | :--- |
| **Notice & Explicit Consent** | `ClinicalAssessmentRequest` enforces `consent_granted=True` via Pydantic model validator; non-consented requests return HTTP `422` or `403` when withdrawn. | `platform-core/src/platform_core/data_contracts/vitalsense.py`, `products/vitalsense/src/vitalsense/api/router.py` |
| **Purpose Limitation** | Consent records bind explicitly to enumerated purposes (`risk_screening_demo`, `research_eval`). | `ConsentRecord` in `platform_core/serving/db.py` |
| **Right to Correction & Erasure** | `DELETE /api/v1/vitalsense/consent/{patient_id}` deletes consent and clinical override feedback rows while logging a de-identified audit trail event. | `erase_patient_data` in `vitalsense/api/router.py` |
| **Data Minimization & De-identification** | Regex PII scrubber strips email, phone numbers, Aadhaar-like 12-digit IDs, and PAN strings before storing notes; salted SHA-256 pseudonymization & `k>=5` k-anonymity verification. | `platform-core/src/platform_core/privacy/scrubber.py` |
| **Formal Differential Privacy (Training)** | Federated multi-hospital simulation uses Opacus RDP accounting (`DP-SGD`) so patient records stay within local hospital partitions with audited $(\varepsilon, \delta)$ budgets. | `platform_core/src/platform_core/privacy/dp_trainer.py`, `vitalsense/federated/simulation.py` |
| **Security Safeguards & Auditability** | RBAC JWT authentication (`patient`, `doctor`, `admin`, `seller`, `analyst`), SQL-backed `audit_logs`, and `allow_inf_nan=False` schema validation. | `platform-core/src/platform_core/serving/auth.py`, `db.py` |

---

## 2. Healthcare Interoperability Boundary (FHIR R4 & ABDM/ABHA)

- `products/vitalsense/src/vitalsense/clinical/fhir_abdm.py` generates structurally valid **FHIR R4** `Bundle` JSON envelopes (`Patient`, `Observation`, `RiskAssessment`) and **ABDM / ABHA** mock link tokens.
- **Explicit Boundary:** There is **zero live connection** to India's National Health Authority (NHA) ABDM gateway or HIE-CM sandbox. ABHA identifiers (`91-XXXX-XXXX-XXXX`) are strictly validated as synthetic demo formats (`is_mock_only=True`).

---

## 3. E-Commerce Pricing Ethics & Legal Metrology (PriceMind)

- **Indian MRP Cap Rule:** `PriceGuardrailEngine` in `pricemind/business/guardrails.py` enforces `final_price <= mrp_cap` across every quote and constrained RL step, reflecting Legal Metrology (Packaged Commodities) rules against charging above printed Maximum Retail Price.
- **Zero Demographic / Proxy Price Discrimination:** `PROHIBITED_PRICING_ATTRIBUTES` (`pincode`, `zip_code`, `gender`, `religion`, `caste`, `race`, `health_condition`, etc.) are blocked at the feature-engineering contract layer and continuously audited via Fairlearn `MetricFrame` (`audit_pricemind_fairlearn_parity`) and `audit_pricing_proxy_fairness`.
- **Diagnostic Lab Bridge Rule (`lab-demand-pricing`):** Pricing discounts may vary **only** by operational slot utilization, reagent expiry, and bundle economics — never by patient diagnosis, medical urgency, or risk tier.
