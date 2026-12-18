export type Locale = "en" | "hi" | "kn" | "ur";

export interface TranslationBundle {
  dir: "ltr" | "rtl";
  appTitle: string;
  disclaimer: string;
  tabs: {
    patient: string;
    doctor: string;
    seller: string;
    lab: string;
    mlops: string;
  };
  patient: {
    heading: string;
    sbpLabel: string;
    glucoseLabel: string;
    bmiLabel: string;
    voiceBtn: string;
    submitBtn: string;
    queueOfflineBtn: string;
    whatIfHeading: string;
  };
  guide: {
    glossaryNav: string;
    replayTourBtn: string;
    simpleView: string;
    technicalView: string;
    whatIsThisTag: string;
    analogyLabel: string;
    indiaWhyLabel: string;
    whatJustHappenedTitle: string;
    checklistTitle: string;
    onboardingHeading: string;
    onboardingSub: string;
    skipOnboarding: string;
  };
  offlineBanner: string;
}

export const TRANSLATIONS: Record<Locale, TranslationBundle> = {
  en: {
    dir: "ltr",
    appTitle: "VitalSense & PriceMind ML Platform",
    disclaimer:
      "NOT A MEDICAL DEVICE. VitalSense is an educational & research prototype on public/synthetic data only.",
    tabs: {
      patient: "Patient View",
      doctor: "Doctor View",
      seller: "Seller View",
      lab: "Lab Bridge (MedX)",
      mlops: "Admin / MLOps",
    },
    patient: {
      heading: "Vitals Screening & What-If Simulator",
      sbpLabel: "Systolic BP (mmHg)",
      glucoseLabel: "Glucose (mg/dL)",
      bmiLabel: "BMI (kg/m²)",
      voiceBtn: "Voice Input (Web Speech)",
      submitBtn: "Run Screening",
      queueOfflineBtn: "Queue Vitals Offline",
      whatIfHeading: "Educational Counterfactual Sliders",
    },
    guide: {
      glossaryNav: "Glossary",
      replayTourBtn: "Tour",
      simpleView: "Simple view",
      technicalView: "Technical view",
      whatIsThisTag: "What is this?",
      analogyLabel: "Real-life analogy",
      indiaWhyLabel: "Why it matters in India",
      whatJustHappenedTitle: "What just happened? (Pipeline Trace)",
      checklistTitle: "Guided Progress",
      onboardingHeading: "Welcome to VitalMind — What do you want to try?",
      onboardingSub: "Pick your perspective for a 4-step interactive tour. No jargon required.",
      skipOnboarding: "Explore on my own",
    },
    offlineBanner: "Offline mode detected — queued vitals will sync automatically on reconnect.",
  },
  hi: {
    dir: "ltr",
    appTitle: "VitalSense और PriceMind एमएल प्लेटफ़ॉर्म",
    disclaimer:
      "यह चिकित्सीय उपकरण नहीं है। VitalSense केवल सार्वजनिक और सिंथेटिक डेटा पर आधारित शैक्षिक प्रोटोटाइप है।",
    tabs: {
      patient: "रोगी दृश्य",
      doctor: "डॉक्टर दृश्य",
      seller: "विक्रेता दृश्य",
      lab: "लैब ब्रिज (MedX)",
      mlops: "एडमिन / MLOps",
    },
    patient: {
      heading: "वाइटल्स स्क्रीनिंग और व्हाट-इफ सिम्युलेटर",
      sbpLabel: "सिस्टोलिक बीपी (mmHg)",
      glucoseLabel: "ग्लूकोज़ (mg/dL)",
      bmiLabel: "बीएमआई (BMI)",
      voiceBtn: "आवाज़ से दर्ज करें",
      submitBtn: "स्क्रीनिंग चलाएँ",
      queueOfflineBtn: "ऑफ़लाइन सेव करें",
      whatIfHeading: "शैक्षिक जीवनशैली सिम्युलेटर",
    },
    guide: {
      glossaryNav: "शब्दावली",
      replayTourBtn: "गाइड",
      simpleView: "सरल दृश्य",
      technicalView: "तकनीकी दृश्य",
      whatIsThisTag: "यह क्या है?",
      analogyLabel: "आसान उदाहरण",
      indiaWhyLabel: "भारत में महत्व",
      whatJustHappenedTitle: "अभी क्या हुआ? (स्टेप-दर-स्टेप)",
      checklistTitle: "प्रगति सूची",
      onboardingHeading: "VitalMind में आपका स्वागत है — आप क्या आज़माना चाहते हैं?",
      onboardingSub: "4-चरण इंटरैक्टिव टूर के लिए अपनी भूमिका चुनें।",
      skipOnboarding: "ख़ुद देखें",
    },
    offlineBanner: "ऑफ़लाइन मोड — कनेक्शन वापस आने पर डेटा अपने आप सिंक होगा।",
  },
  kn: {
    dir: "ltr",
    appTitle: "VitalSense ಮತ್ತು PriceMind ML ವೇದಿಕೆ",
    disclaimer:
      "ಇದು ವೈದ್ಯಕೀಯ ಸಾಧನವಲ್ಲ. VitalSense ಕೇವಲ ಸಾರ್ವಜನಿಕ ಮತ್ತು ಸಿಂಥೆಟಿಕ್ ಡೇಟಾದ ಶೈಕ್ಷಣಿಕ ಮಾದರಿಯಾಗಿದೆ.",
    tabs: {
      patient: "ರೋಗಿಯ ನೋಟ",
      doctor: "ವೈದ್ಯರ ನೋಟ",
      seller: "ಮಾರಾಟಗಾರರ ನೋಟ",
      lab: "ಲ್ಯಾಬ್ ಬ್ರಿಡ್ಜ್ (MedX)",
      mlops: "ನಿರ್ವಾಹಕ / MLOps",
    },
    patient: {
      heading: "ವೈಟಲ್ಸ್ ತಪಾಸಣೆ ಮತ್ತು ವಾಟ್-ಇಫ್ ಸಿಮ್ಯುಲೇಟರ್",
      sbpLabel: "ಸಿಸ್ಟೊಲಿಕ್ ಬಿಪಿ (mmHg)",
      glucoseLabel: "ಗ್ಲೂಕೋಸ್ (mg/dL)",
      bmiLabel: "ಬಿಎಂಐ (BMI)",
      voiceBtn: "ಧ್ವನಿ ಇನ್‌ಪುಟ್",
      submitBtn: "ತಪಾಸಣೆ ನಡೆಸಿ",
      queueOfflineBtn: "ಆಫ್‌ಲೈನ್ ಉಳಿಸಿ",
      whatIfHeading: "ಶೈಕ್ಷಣಿಕ ಜೀವನಶೈಲಿ ಸ್ಲೈಡರ್‌ಗಳು",
    },
    guide: {
      glossaryNav: "ಪದಕೋಶ",
      replayTourBtn: "ಮಾರ್ಗದರ್ಶಿ",
      simpleView: "ಸರಳ ನೋಟ",
      technicalView: "ತಾಂತ್ರಿಕ ನೋಟ",
      whatIsThisTag: "ಇದು ಏನು?",
      analogyLabel: "ಸರಳ ಉದಾಹರಣೆ",
      indiaWhyLabel: "ಭಾರತದಲ್ಲಿ ಪ್ರಾಮುಖ್ಯತೆ",
      whatJustHappenedTitle: "ಈಗ ಏನಾಯಿತು? (ಹಂತ-ಹಂತವಾಗಿ)",
      checklistTitle: "ಪ್ರಗತಿ ಪಟ್ಟಿ",
      onboardingHeading: "VitalMind ಗೆ ಸ್ವಾಗತ — ನೀವು ಏನನ್ನು ಪ್ರಯತ್ನಿಸಲು ಬಯಸುತ್ತೀರಿ?",
      onboardingSub: "4-ಹಂತದ ಮಾರ್ಗದರ್ಶಿ ಪ್ರವಾಸಕ್ಕಾಗಿ ನಿಮ್ಮ ಪಾತ್ರವನ್ನು ಆಯ್ಕೆಮಾಡಿ.",
      skipOnboarding: "ನಾನೇ ನೋಡುತ್ತೇನೆ",
    },
    offlineBanner: "ಆಫ್‌ಲೈನ್ ಮೋಡ್ — ನೆಟ್‌ವರ್ಕ್ ಬಂದಾಗ ಡೇಟಾ ಸ್ವಯಂಚಾಲಿತವಾಗಿ ಸಿಂಕ್ ಆಗುತ್ತದೆ.",
  },
  ur: {
    dir: "rtl",
    appTitle: "VitalSense اور PriceMind ایم ایل پلیٹ فارم",
    disclaimer:
      "یہ طبی آلہ نہیں ہے۔ VitalSense صرف عوامی اور مصنوعی ڈیٹا پر مبنی تعلیمی نمونہ ہے۔",
    tabs: {
      patient: "مریض کا منظر",
      doctor: "ڈاکٹر کا منظر",
      seller: "فروخت کنندہ",
      lab: "لیب برج (MedX)",
      mlops: "ایڈمن / MLOps",
    },
    patient: {
      heading: "وائٹلز اسکریننگ اور واٹ-اف سمیولیٹر",
      sbpLabel: "سسٹولک بی پی (mmHg)",
      glucoseLabel: "گلوکوز (mg/dL)",
      bmiLabel: "بی ایم آئی (BMI)",
      voiceBtn: "آواز سے اندراج",
      submitBtn: "اسکریننگ چلائیں",
      queueOfflineBtn: "آف لائن محفوظ کریں",
      whatIfHeading: "تعلیمی کاؤنٹر فیکچوئل سلائیڈرز",
    },
    guide: {
      glossaryNav: "لغت",
      replayTourBtn: "رہنمائی",
      simpleView: "آسان منظر",
      technicalView: "تکنیکی منظر",
      whatIsThisTag: "یہ کیا ہے؟",
      analogyLabel: "آسان مثال",
      indiaWhyLabel: "بھارت میں اہمیت",
      whatJustHappenedTitle: "ابھی کیا ہوا؟ (مراحل)",
      checklistTitle: "پیش رفت فہرست",
      onboardingHeading: "VitalMind میں خوش آمدید — آپ کیا آزمانا چاہتے ہیں؟",
      onboardingSub: "انٹرایکٹو گائیڈ کے لیے اپنا کردار منتخب کریں۔",
      skipOnboarding: "خود دیکھیں",
    },
    offlineBanner: "آف لائن موڈ — انٹرنیٹ بحال ہونے پر ڈیٹا خودکار طور پر سنک ہو جائے گا۔",
  },
};
