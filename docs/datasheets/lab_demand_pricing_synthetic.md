# Datasheet: Lab-Demand-Pricing Synthetic Dataset (Bridge Module)

Following Gebru et al. (*Datasheets for Datasets*, 2021):

## 1. Motivation
- **Purpose:** Evaluate demand-based slot balancing, preventive test bundle discounts, and reagent-expiry-aware offers for an offline-first diagnostic lab workflow (MedX integration concept).

## 2. Ethical Exclusion Contract (Hard Rule)
- By design and enforced via `LAB_SLOT_PRICING_SCHEMA` and `PROHIBITED_CLINICAL_PRICING_FIELDS` in `platform_core.data_contracts.lab_pricing`, **zero** patient health fields (`patient_id`, `diagnosis`, `risk_score`, `clinical_urgency`, `symptoms`, `triage_level`, lab values) may ever enter the pricing schema or feature vector.
- Pricing responds **only** to operational capacity (`slot_utilization_ratio`, `hour_of_day`), bundle structure (`is_bundle`, `bundle_size`), and perishable inventory (`reagent_days_to_expiry`) bounded by `mrp_cap_inr`.

## 3. Limitations
- Entirely synthetic dataset; real diagnostic lab adoption requires local regulatory/tax review and clinic-level capacity validation.
