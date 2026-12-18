export type GlossaryCategory =
  | "VitalSense (Health)"
  | "PriceMind (Pricing)"
  | "Lab Bridge"
  | "MLOps & Privacy";

export interface GlossaryEntry {
  id: string;
  term: string;
  shortLabel: string;
  category: GlossaryCategory;
  simple: string;
  eli12: string;
  example: string;
  hiShort?: string;
  knShort?: string;
}

export const GLOSSARY_ENTRIES: GlossaryEntry[] = [
  {
    id: "auroc",
    term: "AUROC (Area Under ROC Curve)",
    shortLabel: "AUROC",
    category: "VitalSense (Health)",
    simple:
      "How reliably the model ranks a higher-risk person above a lower-risk person (0.50 is coin flip, 1.00 is perfect).",
    eli12:
      "Imagine lining up 10 sick people and 10 healthy people. AUROC tells us how often the computer gives the sick person a higher warning number.",
    example: "AUROC 0.82 = correctly ranks a sick patient above a healthy one 82% of the time.",
    hiShort: "यह मापता है कि मॉडल बीमार व्यक्ति को स्वस्थ व्यक्ति से कितनी बार सही तरीके से ऊपर रैंक करता है।",
    knShort: "ಅನಾರೋಗ್ಯ ಪೀಡಿತರನ್ನು ಆರೋಗ್ಯವಂತರಿಗಿಂತ ಎಷ್ಟು ನಿಖರವಾಗಿ ಮಾದರಿ ಗುರುತಿಸುತ್ತದೆ ಎಂಬ ಅಳತೆ.",
  },
  {
    id: "conformal",
    term: "Conformal Deferral (Uncertainty Check)",
    shortLabel: "Conformal Deferral",
    category: "VitalSense (Health)",
    simple:
      "A safety rule that refuses to guess on borderline patients and automatically sends them to a human doctor.",
    eli12:
      "Instead of forcing a student to guess on a tricky exam question, the AI raises its hand and says: 'I am not sure—let the doctor look at this.'",
    example: "When blood sugar and BP sit near the gray zone, the patient goes to the Doctor Queue.",
    hiShort: "जब एआई को पक्का भरोसा नहीं होता, तो वह खुद अंदाज़ा न लगाकर केस डॉक्टर को भेज देता है।",
    knShort: "ಎಐಗೆ ಖಚಿತತೆ ಇಲ್ಲದಿದ್ದಾಗ ತಾನೇ ಊಹಿಸದೆ ವೈದ್ಯರ ಪರಿಶೀಲನೆಗೆ ಕಳುಹಿಸುವ ಸುರಕ್ಷತಾ ನಿಯಮ.",
  },
  {
    id: "shap",
    term: "SHAP (Feature Attribution)",
    shortLabel: "SHAP Drivers",
    category: "VitalSense (Health)",
    simple:
      "Shows exactly how much each health measurement pushed the risk score up or down.",
    eli12:
      "Like a scorecard that splits your final grade to show which subjects helped you most and which hurt your score.",
    example: "Glucose 168 mg/dL pushed risk up +0.14 while young age pulled risk down -0.05.",
    hiShort: "बताता है कि किस स्वास्थ्य जांच (जैसे शुगर या बीपी) ने जोखिम स्कोर को कितना बढ़ाया या घटाया।",
    knShort: "ಪ್ರತಿ ಆರೋಗ್ಯ ಅಳತೆ (ಸಕ್ಕರೆ, ಬಿಪಿ) ಅಪಾಯದ ಅಂಕವನ್ನು ಎಷ್ಟು ಹೆಚ್ಚಿಸಿದೆ ಅಥವಾ ಕಡಿಮೆ ಮಾಡಿದೆ ಎಂದು ತೋರಿಸುತ್ತದೆ.",
  },
  {
    id: "counterfactual",
    term: "Counterfactual (What-If Simulation)",
    shortLabel: "Counterfactual",
    category: "VitalSense (Health)",
    simple:
      "Answers 'What small, realistic lifestyle change would safely bring my risk score down?'",
    eli12:
      "A time-machine test: 'If I eat less salt and bring my blood pressure down by 15 points, what happens to my risk?'",
    example: "Lowering glucose from 168 to 120 mg/dL drops estimated screening risk sharply.",
  },
  {
    id: "ece",
    term: "ECE (Expected Calibration Error)",
    shortLabel: "ECE",
    category: "VitalSense (Health)",
    simple:
      "Checks whether a '70% risk' warning actually happens about 70% of the time in reality.",
    eli12:
      "If a weather app says '70% chance of rain' across 10 days, it should actually rain on about 7 of them. Lower ECE means more honest percentages.",
    example: "ECE 0.045 means probabilities match real outcomes within ~4.5 percentage points.",
  },
  {
    id: "dpdp",
    term: "DPDP Act 2023 (Consent & Erasure)",
    shortLabel: "DPDP 2023",
    category: "MLOps & Privacy",
    simple:
      "India's Digital Personal Data Protection law requiring clear user permission and the right to delete your data.",
    eli12:
      "Your health data belongs to you—the app must ask clearly before saving anything and must delete everything when you click Erase.",
    example: "Clicking DELETE /consent/{id} removes stored feedback and logs an anonymized audit entry.",
  },
  {
    id: "epsilon",
    term: "Differential Privacy Budget (ε / Epsilon)",
    shortLabel: "Epsilon (ε)",
    category: "MLOps & Privacy",
    simple:
      "Measures how strongly patient records are mathematically disguised during AI training (smaller ε = stronger privacy).",
    eli12:
      "Adds tiny controlled static noise during training so a model learns general health patterns without memorizing any single patient.",
    example: "Flower 4-hospital training achieves 0.862 AUROC with privacy budget ε = 8.30.",
  },
  {
    id: "federated_learning",
    term: "Federated Learning (Flower FedAvg)",
    shortLabel: "Federated FL",
    category: "MLOps & Privacy",
    simple:
      "Hospitals train AI together by sharing math updates instead of ever sending raw patient files outside their building.",
    eli12:
      "Instead of mailing all hospital diaries to one central office, each hospital learns locally and shares only the summary lessons.",
    example: "4 regional hospitals (Mumbai, Bengaluru, Jaipur, Kochi) collaborate privately.",
  },
  {
    id: "fhir",
    term: "FHIR R4 / ABDM Envelope (Mock)",
    shortLabel: "FHIR R4",
    category: "VitalSense (Health)",
    simple:
      "An international medical-record data format used to exchange summaries safely between clinics and India's ABDM framework.",
    eli12:
      "A universal digital form so Clinic A's computer and Hospital B's computer read blood pressure the same way.",
    example: "In this repo, FHIR & ABHA exports are structural offline demos marked NOT_A_MEDICAL_DEVICE_MOCK.",
  },
  {
    id: "mrp",
    term: "Legal MRP Cap (Price Guardrail)",
    shortLabel: "MRP Cap",
    category: "PriceMind (Pricing)",
    simple:
      "A hard rule ensuring dynamic prices can never exceed India's printed Maximum Retail Price or drop below product cost.",
    eli12:
      "Safety bumpers on a bowling lane: the AI can suggest prices, but steel rails stop it from gouging buyers or losing money.",
    example: "Even in Diwali peak demand, PriceMind clamps any raw quote > ₹1,400 down to ₹1,400.",
  },
  {
    id: "rl_cql",
    term: "Constrained & Offline RL (SAC / CQL / IQL)",
    shortLabel: "Constrained RL",
    category: "PriceMind (Pricing)",
    simple:
      "Trial-and-error pricing AI trained safely on historical store logs without doing risky price experiments on live shoppers.",
    eli12:
      "Practicing flights inside a computer simulator using past flight logs before ever flying a real plane with passengers.",
    example: "Offline CQL earns strong simulated profit with 0.0% MRP or margin violations.",
  },
  {
    id: "ope",
    term: "Off-Policy Evaluation (Doubly Robust OPE)",
    shortLabel: "Doubly Robust OPE",
    category: "PriceMind (Pricing)",
    simple:
      "Estimates how well a new pricing rule would perform using old records before exposing real customers to it.",
    eli12:
      "Checking how a new cricket batting order would have scored in last season's matches before changing today's lineup.",
    example: "Reports a 95% confidence range instead of a single optimistic guess.",
  },
  {
    id: "cuped",
    term: "Sequential A/B Test + CUPED",
    shortLabel: "CUPED A/B",
    category: "PriceMind (Pricing)",
    simple:
      "Compares two pricing strategies cleanly using past customer buying history to reduce noise and stop early if conversion drops.",
    eli12:
      "Comparing two teaching methods while accounting for each student's previous marks—so you spot winners faster and protect students.",
    example: "Triggers an automatic stop banner if cart abandonment spikes above threshold.",
  },
  {
    id: "shadow_mode",
    term: "Shadow Mode Pricing",
    shortLabel: "Shadow Mode",
    category: "PriceMind (Pricing)",
    simple:
      "Runs the new AI model silently beside the current price system and logs what it WOULD have charged without changing buyer prices.",
    eli12:
      "A trainee co-pilot writing down every turn they would take while the senior captain still flies safely.",
    example: "Shows live store price vs Shadow AI candidate delta before promotion.",
  },
  {
    id: "equalized_odds",
    term: "Proxy Fairness & Equalized Odds",
    shortLabel: "Fairlearn Audit",
    category: "PriceMind (Pricing)",
    simple:
      "Verifies that healthcare accuracy stays fair across rural/urban groups and store prices never depend on pincode or gender.",
    eli12:
      "Checking the umpire makes the same fair call for every neighborhood and never charges higher prices based on someone's address.",
    example: "Passing 'pincode' into PriceMind features triggers an immediate schema rejection.",
  },
  {
    id: "reagent_expiry",
    term: "Reagent-Expiry & Off-Peak Load Balancing",
    shortLabel: "Lab Slot Smoothing",
    category: "Lab Bridge",
    simple:
      "Discounts empty afternoon clinic slots or near-expiry test kits to prevent crowding and chemical waste—never based on patient illness.",
    eli12:
      "Like cinema matinee discounts for empty afternoon shows, while strictly refusing to charge sicker patients extra.",
    example: "Empty 2 PM slot + expiring kit reduces quote from ₹1,000 to ₹670; passing risk_score returns HTTP 422.",
  },
  {
    id: "onnx",
    term: "ONNX INT8 Quantized Inference",
    shortLabel: "ONNX INT8",
    category: "MLOps & Privacy",
    simple:
      "Compresses the trained PyTorch model into an ultra-fast 8-bit CPU format (~0.085 ms p95 latency).",
    eli12:
      "Packing heavy luggage into neat travel cubes so the AI answers instantly even on an ordinary laptop without an expensive GPU.",
    example: "VitalSense assessment runs locally in milliseconds with OpenTelemetry trace timing.",
  },
  {
    id: "drift",
    term: "Evidently Data Drift & Model Degraded Banner",
    shortLabel: "Data Drift",
    category: "MLOps & Privacy",
    simple:
      "Alerts engineers automatically when today's incoming patient/store inputs look very different from what the model trained on.",
    eli12:
      "A warning light on your car dashboard when road conditions suddenly turn icy so the driver slows down or switches modes.",
    example: "If incoming patient age/glucose shifts sharply, the amber MODEL DEGRADED banner triggers one-click rollback.",
  },
];

export const GLOSSARY_MAP: Record<string, GlossaryEntry> = Object.fromEntries(
  GLOSSARY_ENTRIES.map((e) => [e.id, e])
);
