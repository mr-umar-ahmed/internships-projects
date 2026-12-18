import type { Locale } from "@/lib/i18n";

export type GuideTabId = "home" | "patient" | "doctor" | "seller" | "lab" | "mlops";

export interface WhatIsThisContent {
  title: string;
  summary: string;
  analogy: string;
  indiaWhy: string;
}

// # TODO(umar): Customize these core concept definitions in your own words before interviews!
// Keep USE_REFERENCE_GUIDE_COPY = true for default clear explanations, or edit values below.
export const USE_REFERENCE_GUIDE_COPY = true;

export const CORE_CONCEPT_DEFINITIONS: Record<
  "conformalDeferral" | "rewardDesign" | "counterfactualReasoning" | "proxyFairness",
  string
> = {
  // # TODO(umar): Rewrite conformal deferral definition in your preferred framing
  conformalDeferral: USE_REFERENCE_GUIDE_COPY
    ? "Instead of forcing a single yes/no prediction when data looks ambiguous, conformal prediction sets measure uncertainty and automatically hand borderline cases to a clinician."
    : "",
  // # TODO(umar): Explain your multi-objective pricing reward formula (profit + LTV - churn - fairness)
  rewardDesign: USE_REFERENCE_GUIDE_COPY
    ? "The RL agent maximizes profit and long-term customer value while paying penalties for stockouts, customer churn, or violating legal Indian MRP caps."
    : "",
  // # TODO(umar): Explain why counterfactuals must only adjust actionable features (BP, glucose, BMI)
  counterfactualReasoning: USE_REFERENCE_GUIDE_COPY
    ? "Actionable counterfactuals show realistic changes like lowering blood sugar or blood pressure—never impossible suggestions like changing age or genetics."
    : "",
  // # TODO(umar): Summarize why pincode and clinical urgency must be blocked from pricing schemas
  proxyFairness: USE_REFERENCE_GUIDE_COPY
    ? "Geographic proxies like pincode or clinical severity can sneak unfair bias into prices, so strict Pydantic/Pandera contracts block those columns before inference."
    : "",
};

export function formatMetricInWords(
  kind: "auroc" | "ece" | "viol" | "p95" | "epsilon" | "var_drop",
  value: number
): string {
  switch (kind) {
    case "auroc": {
      const pct = Math.round(value * 100);
      return `Correctly ranks a sick patient above a healthy one ${pct}% of the time`;
    }
    case "ece": {
      const pts = (value * 100).toFixed(1);
      return `Predicted probabilities match actual outcomes within ~${pts} percentage points`;
    }
    case "viol":
      return value === 0
        ? "Zero illegal (above MRP) or below-cost prices across every simulation step"
        : `${value.toFixed(1)}% of proposed prices touched safety boundaries`;
    case "p95":
      return `95% of predictions finish in under ${value.toFixed(3)} milliseconds on standard CPU`;
    case "epsilon":
      return `Privacy budget ε=${value.toFixed(2)} hides individual patient records during multi-hospital training`;
    case "var_drop":
      return `Smooths peak vs quiet clinic crowding variance by ${Math.abs(value).toFixed(1)}%`;
  }
}

export const WHAT_IS_THIS_COPY: Record<Locale, Record<GuideTabId, WhatIsThisContent>> = {
  en: {
    home: {
      title: "What is VitalMind?",
      summary:
        "Two real-world AI systems in one safe workspace: a responsible healthcare screening assistant (not a medical device) and an ethical e-commerce + diagnostic lab pricing engine.",
      analogy:
        "Think of it like dual safety belts: a cautious medical co-pilot that asks a doctor whenever unsure, plus a shop manager that adjusts prices without ever breaking rules.",
      indiaWhy:
        "Designed for Indian clinics and MSME sellers: supports offline rural queuing, EN/HI/KN/UR voices, DPDP Act 2023 consent deletion, and legal MRP caps.",
    },
    patient: {
      title: "What is Patient Screening?",
      summary:
        "Checks vitals like blood pressure and glucose to estimate health screening risk, highlights which numbers mattered most, and tests 'what-if' lifestyle improvements.",
      analogy:
        "Like a smart thermometer with explanations—it tells you why your reading looks high, never guesses when blurry, and lets you delete your data anytime.",
      indiaWhy:
        "Helps ASHA/rural health workers prioritize follow-ups across English, Hindi, Kannada, and Urdu even when clinic internet drops out.",
    },
    doctor: {
      title: "What is Clinician Review?",
      summary:
        "Shows cases where the AI refused to auto-decide (conformal deferral), reveals plain feature drivers, strips patient PII from free-text notes, and exports mock FHIR R4 summaries.",
      analogy:
        "Like an attentive medical intern who brings uncertain charts straight to the senior doctor with key lab highlights underlined.",
      indiaWhy:
        "Saves scarce doctor hours in busy Indian OPDs while preserving human final authority and ABDM/FHIR interoperability patterns.",
    },
    seller: {
      title: "What is PriceMind RL?",
      summary:
        "Finds smart product prices that balance buyer demand and stock levels across festival seasons while clamping strictly under Indian Maximum Retail Price (MRP) rules.",
      analogy:
        "Like a seasoned shopkeeper who knows Diwali demand dynamics—with automatic steel guardrails so prices never gouge customers or sell at a loss.",
      indiaWhy:
        "Protects buyers via Indian Legal Metrology MRP caps and rejects pincode-based regional price discrimination.",
    },
    lab: {
      title: "What is the Lab Bridge (MedX)?",
      summary:
        "Reduces morning clinic rush and test-kit spoilage by discounting quiet afternoon slots and bundles—while strictly banning pricing based on patient sickness.",
      analogy:
        "Like off-peak metro or matinee movie tickets: empty 2 PM slots cost less, while emergency or diabetic status NEVER changes the price.",
      indiaWhy:
        "Helps offline-first regional pathology labs balance phlebotomist workload without compromising medical ethics.",
    },
    mlops: {
      title: "What is MLOps & Drift Guard?",
      summary:
        "Continuously monitors incoming data quality, server latency, and sudden demographic shifts—firing a degraded banner and letting engineers roll back in one click.",
      analogy:
        "Like an aircraft cockpit instrument cluster: if sensor readings drift unexpectedly, alarms light up and the pilot switches back to backup instantly.",
      indiaWhy:
        "Ensures models trained on one city or season don't silently fail when deployed to a new region.",
    },
  },
  hi: {
    home: {
      title: "VitalMind क्या है?",
      summary:
        "एक सुरक्षित मंच में दो एआई सिस्टम: एक जिम्मेदार स्वास्थ्य जांच सहायक (मेडिकल डिवाइस नहीं) और एक नैतिक ई-कॉमर्स व लैब प्राइसिंग इंजन।",
      analogy:
        "इसे दोहरे सुरक्षा कवच की तरह समझें: एक सतर्क मेडिकल सहायक जो संदेह होने पर डॉक्टर से सलाह लेता है, और एक दुकान प्रबंधक जो कानून (MRP) कभी नहीं तोड़ता।",
      indiaWhy:
        "भारतीय क्लीनिकों और दुकानों के लिए डिज़ाइन किया गया: ऑफ़लाइन डेटा सेविंग, हिंदी/कन्नड़/अंग्रेज़ी सहायता, DPDP डेटा डिलीशन और MRP सीमा के साथ।",
    },
    patient: {
      title: "रोगी जांच (Screening) क्या है?",
      summary:
        "बीपी और ब्लड शुगर जैसे वाइटल्स से जोखिम का अनुमान लगाता है, मुख्य कारण दिखाता है, और जीवनशैली बदलाव का असर आज़माने देता है।",
      analogy:
        "एक समझदार थर्मामीटर की तरह—जो कारण समझाता है, संदेह होने पर अंदाज़ा नहीं लगाता, और आपका डेटा हटाने का हक देता है।",
      indiaWhy:
        "कम नेटवर्क वाले ग्रामीण क्षेत्रों में भी ऑफ़लाइन और आवाज़ (Voice) की मदद से स्वास्थ्य डेटा रिकॉर्ड करना आसान बनाता है।",
    },
    doctor: {
      title: "डॉक्टर समीक्षा (Review) क्या है?",
      summary:
        "वे मामले दिखाता है जहाँ एआई अनिश्चित था, मुख्य कारण समझाता है, नोट्स से निजी जानकारी (फोन/आधार) हटाता है, और FHIR रिपोर्ट तैयार करता है।",
      analogy:
        "एक मददगार जूनियर डॉक्टर की तरह जो उलझे हुए केस सीनियर डॉक्टर के सामने ज़रूरी पॉइंट्स हाइलाइट करके रखता है।",
      indiaWhy:
        "भीड़भाड़ वाले भारतीय अस्पतालों में डॉक्टरों का समय बचाता है और अंतिम निर्णय हमेशा डॉक्टर के हाथ में रखता है।",
    },
    seller: {
      title: "PriceMind प्राइसिंग क्या है?",
      summary:
        "मांग और स्टॉक के अनुसार सही कीमत सुझाता है, जबकि कीमत को हमेशा भारतीय कानूनी MRP के अंदर और लागत से ऊपर रखता है।",
      analogy:
        "एक अनुभवी दुकानदार की तरह जो त्योहारों की मांग समझता है, लेकिन कानूनी सुरक्षा सीमा (MRP) कभी पार नहीं करता।",
      indiaWhy:
        "भारत के MRP कानूनों का पालन करता है और पिनकोड या लिंग के आधार पर गलत मूल्य भेदभाव को रोकता है।",
    },
    lab: {
      title: "लैब ब्रिज (MedX) क्या है?",
      summary:
        "सुबह की भीड़ कम करने के लिए खाली दोपहर स्लॉट और एक्सपायर होने वाले टेस्ट किट पर छूट देता है—बिना मरीज़ की बीमारी देखे।",
      analogy:
        "सिनेमा के दोपहर शो की छूट जैसा—खाली समय सस्ता है, लेकिन किसी की बीमारी या इमरजेंसी के हिसाब से कीमत कभी नहीं बदलती।",
      indiaWhy:
        "स्थानीय पैथोलॉजी लैब की बर्बादी रोकता है और मरीज़ों के साथ पूरी तरह निष्पक्ष कीमत रखता है।",
    },
    mlops: {
      title: "MLOps और ड्रिफ्ट गार्ड क्या है?",
      summary:
        "एआई डेटा में आने वाले बदलावों (Drift) और सर्वर की गति पर नज़र रखता है, और गड़बड़ी दिखने पर तुरंत चेतावनी व रोलबैक की सुविधा देता है।",
      analogy:
        "गाड़ी के डैशबोर्ड की चेतावनी लाइट की तरह—रास्ता बदलते ही अलर्ट मिलता है ताकि आप सुरक्षित मोड में लौट सकें।",
      indiaWhy:
        "एक शहर में बना एआई दूसरे शहर के अलग डेटा पर चुपचाप गलत न हो जाए, इसकी रक्षा करता है।",
    },
  },
  kn: {
    home: {
      title: "VitalMind ಎಂದರೇನು?",
      summary:
        "ಒಂದೇ ಸುರಕ್ಷಿತ ವೇದಿಕೆಯಲ್ಲಿ ಎರಡು AI ವ್ಯವಸ್ಥೆಗಳು: ಜವಾಬ್ದಾರಿಯುತ ಆರೋಗ್ಯ ತಪಾಸಣೆ ಸಹಾಯಕ (ವೈದ್ಯಕೀಯ ಸಾಧನವಲ್ಲ) ಮತ್ತು ನ್ಯಾಯಸಮ್ಮತ ಬೆಲೆ ನಿರ್ಧಾರಕ ವ್ಯವಸ್ಥೆ.",
      analogy:
        "ಎರಡು ಸುರಕ್ಷತಾ ಕವಚಗಳಂತೆ: ಅನುಮಾನ ಬಂದಾಗ ವೈದ್ಯರನ್ನು ಕೇಳುವ ಸಹಾಯಕ ಮತ್ತು ಕಾನೂನುಬದ್ಧ MRP ಮಿತಿ ಮೀರದ ಅಂಗಡಿ ವ್ಯವಸ್ಥಾಪಕ.",
      indiaWhy:
        "ಭಾರತೀಯ ಕ್ಲಿನಿಕ್ ಮತ್ತು ವ್ಯಾಪಾರಿಗಳಿಗಾಗಿ: ಆಫ್‌ಲೈನ್ ಸೌಲಭ್ಯ, ಕನ್ನಡ/ಹಿಂದಿ/ಇಂಗ್ಲಿಷ್ ಬೆಂಬಲ, DPDP ಡೇಟಾ ಅಳಿಸುವಿಕೆ ಮತ್ತು MRP ರಕ್ಷಣೆ.",
    },
    patient: {
      title: "ರೋಗಿಯ ತಪಾಸಣೆ (Screening) ಎಂದರೇನು?",
      summary:
        "ರಕ್ತದೊತ್ತಡ ಮತ್ತು ಸಕ್ಕರೆ ಮಟ್ಟದ ಆಧಾರದ ಮೇಲೆ ಅಪಾಯವನ್ನು ಅಂದಾಜಿಸುತ್ತದೆ, ಮುಖ್ಯ ಕಾರಣಗಳನ್ನು ತೋರಿಸುತ್ತದೆ ಮತ್ತು ಜೀವನಶೈಲಿ ಬದಲಾವಣೆಯ ಪರಿಣಾಮ ತೋರಿಸುತ್ತದೆ.",
      analogy:
        "ಬುದ್ಧಿವಂತ ಥರ್ಮಾಮೀಟರ್‌ನಂತೆ—ಏಕೆ ಹೆಚ್ಚು ತೋರಿಸುತ್ತಿದೆ ಎಂದು ವಿವರಿಸುತ್ತದೆ, ಅನುಮಾನ ಬಂದರೆ ಊಹೆ ಮಾಡುವುದಿಲ್ಲ.",
      indiaWhy:
        "ಇಂಟರ್ನೆಟ್ ಕಡಿಮೆ ಇರುವ ಗ್ರಾಮೀಣ ಭಾಗದಲ್ಲೂ ಆಫ್‌ಲೈನ್ ಮತ್ತು ಧ್ವನಿ ಮೂಲಕ ಆರೋಗ್ಯ ವಿವರ ಉಳಿಸಲು ಸಹಾಯ ಮಾಡುತ್ತದೆ.",
    },
    doctor: {
      title: "ವೈದ್ಯರ ಪರಿಶೀಲನೆ (Review) ಎಂದರೇನು?",
      summary:
        "AIಗೆ ಖಚಿತತೆ ಇಲ್ಲದ ಪ್ರಕರಣಗಳನ್ನು ವೈದ್ಯರಿಗೆ ತೋರಿಸುತ್ತದೆ, ಫೋನ್/ಆಧಾರ್ ಸಂಖ್ಯೆಗಳನ್ನು ಮರೆಮಾಚುತ್ತದೆ ಮತ್ತು FHIR ವರದಿ ಸಿದ್ಧಪಡಿಸುತ್ತದೆ.",
      analogy:
        "ಗೊಂದಲಮಯ ಪ್ರಕರಣಗಳನ್ನು ಮುಖ್ಯ ಅಂಶಗಳೊಂದಿಗೆ ಹಿರಿಯ ವೈದ್ಯರ ಮುಂದೆ ತರುವ ಸಹಾಯಕ ವೈದ್ಯರಂತೆ.",
      indiaWhy:
        "ಭಾರತದ ಜನನಿಬಿಡ ಆಸ್ಪತ್ರೆಗಳಲ್ಲಿ ವೈದ್ಯರ ಸಮಯ ಉಳಿಸಿ, ಅಂತಿಮ ನಿರ್ಧಾರವನ್ನು ವೈದ್ಯರ ಕೈಯಲ್ಲೇ ಇರಿಸುತ್ತದೆ.",
    },
    seller: {
      title: "PriceMind ಬೆಲೆ ವ್ಯವಸ್ಥೆ ಎಂದರೇನು?",
      summary:
        "ಬೇಡಿಕೆ ಮತ್ತು ಸ್ಟಾಕ್‌ಗೆ ತಕ್ಕಂತೆ ಲಾಭದಾಯಕ ಬೆಲೆ ಸೂಚಿಸುತ್ತದೆ, ಆದರೆ ಭಾರತದ ಕಾನೂನು MRP ಮಿತಿ ಮತ್ತು ವೆಚ್ಚದ ಮಿತಿಯನ್ನು ಎಂದಿಗೂ ಮೀರುವುದಿಲ್ಲ.",
      analogy:
        "ಹಬ್ಬದ ಬೇಡಿಕೆ ಅರ್ಥಮಾಡಿಕೊಳ್ಳುವ ಬುದ್ಧಿವಂತ ವ್ಯಾಪಾರಿಯಂತೆ—ಗ್ರಾಹಕರಿಗೆ ಮೋಸವಾಗದಂತೆ ಸುರಕ್ಷತಾ ಗಡಿಗಳೊಂದಿಗೆ.",
      indiaWhy:
        "ಭಾರತದ MRP ಕಾನೂನು ಪಾಲಿಸುತ್ತದೆ ಮತ್ತು ಪಿನ್‌ಕೋಡ್ ಆಧಾರಿತ ಅನ್ಯಾಯದ ಬೆಲೆ ಬದಲಾವಣೆಯನ್ನು ತಡೆಯುತ್ತದೆ.",
    },
    lab: {
      title: "ಲ್ಯಾಬ್ ಬ್ರಿಡ್ಜ್ (MedX) ಎಂದರೇನು?",
      summary:
        "ಬೆಳಗಿನ ದಟ್ಟಣೆ ಕಡಿಮೆ ಮಾಡಲು ಖಾಲಿ ಮಧ್ಯಾಹ್ನದ ಸ್ಲಾಟ್ ಮತ್ತು ಅವಧಿ ಮುಗಿಯುವ ಕಿಟ್‌ಗಳಿಗೆ ರಿಯಾಯಿತಿ ನೀಡುತ್ತದೆ—ರೋಗಿಯ ಕಾಯಿಲೆ ನೋಡದೆಯೇ.",
      analogy:
        "ಸಿನಿಮಾ ಮ್ಯಾಟಿನಿ ರಿಯಾಯಿತಿಯಂತೆ: ಖಾಲಿ ಸಮಯ ಅಗ್ಗ, ಆದರೆ ರೋಗಿಯ ಅನಾರೋಗ್ಯದಿಂದ ಬೆಲೆ ಬದಲಾಗುವುದಿಲ್ಲ.",
      indiaWhy:
        "ಸ್ಥಳೀಯ ಪ್ಯಾಥಾಲಜಿ ಲ್ಯಾಬ್‌ಗಳ ವ್ಯರ್ಥವನ್ನು ತಪ್ಪಿಸಿ ಎಲ್ಲರಿಗೂ ನ್ಯಾಯಸಮ್ಮತ ಬೆಲೆ ನೀಡುತ್ತದೆ.",
    },
    mlops: {
      title: "MLOps ಮತ್ತು ಡ್ರಿಫ್ಟ್ ಗಾರ್ಡ್ ಎಂದರೇನು?",
      summary:
        "ಹೊಸ ಡೇಟಾದಲ್ಲಿನ ಬದಲಾವಣೆ (Drift) ಮತ್ತು ಸರ್ವರ್ ವೇಗವನ್ನು ಗಮನಿಸಿ, ದೋಷ ಕಂಡರೆ ಎಚ್ಚರಿಕೆ ನೀಡಿ ಹಳೆಯ ಮಾದರಿಗೆ ಮರಳಲು ಸಹಾಯ ಮಾಡುತ್ತದೆ.",
      analogy:
        "ಕಾರಿನ ಡ್ಯಾಶ್‌ಬೋರ್ಡ್ ಎಚ್ಚರಿಕೆ ದೀಪದಂತೆ—ರಸ್ತೆ ಬದಲಾದಾಗ ತಕ್ಷಣ ಸುರಕ್ಷಿತ ಕ್ರಮಕ್ಕೆ ಸೂಚನೆ ನೀಡುತ್ತದೆ.",
      indiaWhy:
        "ಒಂದು ನಗರದಲ್ಲಿ ತರಬೇತಿ ಪಡೆದ AI ಬೇರೆ ಭಾಗದ ಡೇಟಾದಲ್ಲಿ ಮೌನವಾಗಿ ತಪ್ಪು ಮಾಡದಂತೆ ತಡೆಯುತ್ತದೆ.",
    },
  },
  ur: {
    home: {
      title: "VitalMind کیا ہے؟",
      summary:
        "ایک محفوظ پلیٹ فارم میں دو اے آئی نظام: ذمہ دار ہیلتھ اسکریننگ اسسٹنٹ (طبی آلہ نہیں) اور منصفانہ قیمت کا انجن۔",
      analogy:
        "دوہرے حفاظتی نظام کی طرح: ایک محتاط طبی مددگار جو شک ہونے پر ڈاکٹر سے پوچھتا ہے، اور ایک دکاندار جو MRP قانون کبھی نہیں توڑتا۔",
      indiaWhy:
        "بھارتی کلینکس اور دکانداروں کے لیے تیار: آف لائن سہولت، اردو/ہندی/کنڑ زبانیں، DPDP ڈیٹا ڈیلیٹ اور MRP کی حد۔",
    },
    patient: {
      title: "مریض اسکریننگ کیا ہے؟",
      summary:
        "بلڈ پریشر اور شوگر سے خطرے کا اندازہ لگاتا ہے، اہم اسباب دکھاتا ہے اور طرزِ زندگی بدلنے کا اثر دکھاتا ہے۔",
      analogy:
        "ایک سمجھدار تھرمامیٹر کی طرح جو وجہ بتاتا ہے اور شک ہونے پر اندازہ نہیں لگاتا۔",
      indiaWhy: "کم انٹرنیٹ والے علاقوں میں بھی آواز اور آف لائن موڈ میں کام کرتا ہے۔",
    },
    doctor: {
      title: "ڈاکٹر کا جائزہ کیا ہے؟",
      summary:
        "مشتبہ کیسز ڈاکٹر کو بھیجتا ہے، نوٹس سے فون/آدھار ہٹاتا ہے اور FHIR خلاصہ بناتا ہے۔",
      analogy: "ایک معاون ڈاکٹر کی طرح جو اہم نکات نشان زد کر کے سینئر ڈاکٹر کے پاس لاتا ہے۔",
      indiaWhy: "ڈاکٹروں کا قیمتی وقت بچاتا ہے اور حتمی فیصلہ انسان کے ہاتھ میں رکھتا ہے۔",
    },
    seller: {
      title: "PriceMind پرائسنگ کیا ہے؟",
      summary: "طلب اور اسٹاک کے مطابق قیمت تجویز کرتا ہے مگر MRP قانون سے کبھی باہر نہیں جاتا۔",
      analogy: "ایک تجربہ کار تاجر کی طرح جو قانونی حد کے اندر رہ کر قیمت طے کرے۔",
      indiaWhy: "پن کوڈ کی بنیاد پر ناجائز قیمتوں کو سختی سے روکتا ہے۔",
    },
    lab: {
      title: "لیب برج (MedX) کیا ہے؟",
      summary:
        "خالی دوپہر کے اوقات پر رعایت دیتا ہے—مریض کی بیماری سے قیمت کا کوئی تعلق نہیں ہوتا۔",
      analogy: "خالی شو کے ٹکٹ کی رعایت جیسا، بیماری کی بنیاد پر کبھی قیمت نہیں بڑھتی۔",
      indiaWhy: "مقامی لیبارٹریوں میں بھیڑ کم کرنے میں مدد دیتا ہے۔",
    },
    mlops: {
      title: "MLOps اور ڈرفٹ گارڈ کیا ہے؟",
      summary: "نئے ڈیٹا میں تبدیلی کی نگرانی کرتا ہے اور خرابی پر فوری رول بیک دیتا ہے۔",
      analogy: "گاڑی کے ڈیش بورڈ کی وارننگ لائٹ کی طرح۔",
      indiaWhy: "مختلف شہروں کے ڈیٹا پر ماڈل کی درستگی برقرار رکھتا ہے۔",
    },
  },
};
