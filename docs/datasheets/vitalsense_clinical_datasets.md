# Datasheet: VitalSense Public & Synthetic Clinical Datasets

> **Disclaimer:** NOT A MEDICAL DEVICE. All datasets below are public benchmarks or synthetic simulations used strictly for educational and ML engineering demonstration.

Following Gebru et al. (*Datasheets for Datasets*, 2021):

## 1. Motivation
- **Purpose:** Train and benchmark multi-task chronic-disease risk screening, calibration, uncertainty/deferral, and Explainable AI (XAI) workflows without using real patient records.
- **Creators / Curators:** Public benchmark creators (UCI ML Repository, NIDDK, Kaggle contributors) and VitalSense synthetic Indian-style cohort generator (`products/vitalsense/configs/synthea_indian_cohort.json`).

## 2. Composition & Sources
| Dataset | Source | Approximate Scope | Target Tasks |
| :--- | :--- | :--- | :--- |
| PIMA Indians Diabetes (`diabetes.csv`) | NIDDK / UCI | Female patients of Pima Indian heritage, 8 clinical features | Diabetes (`Outcome`) |
| Statlog & Cleveland Heart Disease | UCI ML Repository | 13 cardiac features + binary presence | CVD (`target`) |
| UCI Chronic Kidney Disease (`kidney_disease.csv`) | UCI ML Repository | 24 clinical/lab features (notable missingness & string noise) | CKD (`target`) |
| Healthcare Stroke (`stroke.csv`) | Kaggle Public | Demographics, hypertension, heart disease, avg glucose, BMI | Stroke (`stroke`, imbalanced) |
| Synthea Indian-Style Cohort | Synthetic Generator (`vitalsense.data.download`) | Age, sex, urban/rural Indian-style regions, 4 hospital sites, 6-step vitals time-series | Multi-task DM/HTN/CVD/CKD + Federated non-IID |
| MIMIC-IV / III (Optional) | PhysioNet (DUA required) | **Stub only** — not distributed in repo | Longitudinal ICU benchmarks if user supplies local DUA copy |

## 3. Preprocessing & Known Quirks Remediated
- Legacy `merged_health_data.csv` (which zero-padded missing cross-dataset columns) and `processed_heart_disease.csv` (pre-scaled with missing `sex `) were **retired** to `legacy/` and are never used in training.
- `vitalsense.data.audit` strips trailing whitespace (e.g. `'sex '`), normalizes Statlog `{1, 2}` labels to `{0, 1}`, and cleans `\t?` tokens in `kidney_disease.csv`.
- PIMA contains `0` values in `Glucose`, `BloodPressure`, `SkinThickness`, `Insulin`, and `BMI` representing unrecorded measurements; Phase 3 handles these explicitly as missing values rather than true physiological zeros.

## 4. Biases, Limitations & Prohibited Uses
- **Demographic Bias:** PIMA represents only adult women of Pima heritage; Statlog/Cleveland skews toward older male cardiology referrals. Models trained on these cohorts do **not** generalize directly to arbitrary populations.
- **Synthetic Priors:** `synthea_indian_cohort.json` uses simplified synthetic prevalence assumptions and must never be cited as epidemiological evidence.
- **Prohibited Uses:** Clinical diagnosis, triage of real patients, insurance underwriting, or deployment without regulatory clearance.
