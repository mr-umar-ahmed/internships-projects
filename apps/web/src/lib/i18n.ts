export type Locale = "en" | "hi" | "kn" | "ur";

export interface TranslationBundle {
  dir: "ltr" | "rtl";
  appTitle: string;
  disclaimer: string;
  tabs: {
    patient: string;
    doctor: string;
    seller: string;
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
    offlineBanner: "آف لائن موڈ — انٹرنیٹ بحال ہونے پر ڈیٹا خودکار طور پر سنک ہو جائے گا۔",
  },
};
