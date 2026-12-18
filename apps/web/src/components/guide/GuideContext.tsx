"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { driver } from "driver.js";
import type { Locale } from "@/lib/i18n";

export type ViewMode = "simple" | "technical";
export type TourRole = "patient" | "doctor" | "seller" | "lab" | "overview";
export type ChecklistItemId =
  | "screening"
  | "counterfactual"
  | "deferral"
  | "pricing"
  | "lab"
  | "glossary";

export interface ChecklistItemDef {
  id: ChecklistItemId;
  label: string;
  hint: string;
  href: string;
}

export const CHECKLIST_ITEMS: ChecklistItemDef[] = [
  {
    id: "screening",
    label: "Try patient screening",
    hint: "Adjust vitals sliders in Patient tab",
    href: "/workspace?tab=patient",
  },
  {
    id: "counterfactual",
    label: "Run a what-if step",
    hint: "See how reducing BP/glucose drops risk",
    href: "/workspace?tab=patient",
  },
  {
    id: "deferral",
    label: "Inspect doctor deferral",
    hint: "Check cases handed to Doctor Queue",
    href: "/workspace?tab=doctor",
  },
  {
    id: "pricing",
    label: "Test shop MRP guardrail",
    hint: "Quote a Diwali/inventory price in Seller tab",
    href: "/workspace?tab=seller",
  },
  {
    id: "lab",
    label: "Explore lab slot discount",
    hint: "Balance afternoon & near-expiry test kits",
    href: "/workspace?tab=lab",
  },
  {
    id: "glossary",
    label: "Read AI glossary",
    hint: "Search plain-English or ELI12 terms",
    href: "/glossary",
  },
];

interface StoredGuideState {
  locale: Locale;
  viewMode: ViewMode;
  eli12: boolean;
  onboarded: boolean;
  checklist: Record<ChecklistItemId, boolean>;
}

const DEFAULT_CHECKLIST: Record<ChecklistItemId, boolean> = {
  screening: false,
  counterfactual: false,
  deferral: false,
  pricing: false,
  lab: false,
  glossary: false,
};

const STORAGE_KEY = "vitalmind_guide_v1";

interface TourStepConfig {
  selector: string;
  title: string;
  description: string;
}

const TOUR_STEPS: Record<TourRole, TourStepConfig[]> = {
  overview: [
    {
      selector: '[data-tour="tour-hero"]',
      title: "Welcome to VitalMind",
      description:
        "Two real-world AI systems in one calm workspace: safe health screening (VitalSense) and lawful shop + lab pricing (PriceMind).",
    },
    {
      selector: '[data-tour="tour-view-toggle"]',
      title: "Simple vs Technical View",
      description:
        "Keep Simple mode on for plain English sentences, or switch to Technical mode to inspect raw model metrics and ONNX stats.",
    },
    {
      selector: '[data-tour="tour-personas"]',
      title: "Pick Your Role",
      description:
        "Jump straight into Patient, Doctor, Shop Seller, Lab Coordinator, or MLOps Engineer workspaces.",
    },
    {
      selector: '[data-tour="tour-models-section"]',
      title: "Verified Benchmarks Only",
      description:
        "Every accuracy and latency number here is backed by reproducible scripts in our GitHub repository—never guessed.",
    },
    {
      selector: '[data-tour="tour-open-workspace"]',
      title: "Try It Live",
      description:
        "Click Open Workspace anytime to test vitals sliders, pricing guardrails, and step-by-step AI traces.",
    },
  ],
  patient: [
    {
      selector: '[data-tour="tour-what-is-this"]',
      title: "Plain-English Guide",
      description:
        "Every tab opens with a real-life analogy and why it matters in India—plus language support in EN, Hindi, Kannada, and Urdu.",
    },
    {
      selector: '[data-tour="tour-patient-sliders"]',
      title: "Adjust Health Vitals",
      description:
        "Move blood pressure, glucose, or BMI sliders (or use voice entry) to see the live risk estimate update.",
    },
    {
      selector: '[data-tour="tour-patient-risk"]',
      title: "Safety-First Triage",
      description:
        "Borderline readings trigger Conformal Deferral so the AI hands off to a human doctor instead of guessing.",
    },
    {
      selector: '[data-tour="tour-trace-panel"]',
      title: "What Just Happened?",
      description:
        "Click any pipeline step here to inspect input validation, model inference, uncertainty check, and millisecond timing.",
    },
    {
      selector: '[data-tour="tour-glossary-link"]',
      title: "Zero-Jargon Glossary",
      description:
        "Stuck on a term like SHAP, ECE, or Conformal? Open the searchable Glossary with an 'Explain like I'm 12' toggle.",
    },
  ],
  doctor: [
    {
      selector: '[data-tour="tour-what-is-this"]',
      title: "Clinician Triage Assistant",
      description:
        "Designed to save OPD doctor hours while keeping clinicians in final control. Strictly marked Not a Medical Device.",
    },
    {
      selector: '[data-tour="tour-doctor-queue"]',
      title: "Uncertain Case Queue & Triage",
      description:
        "Review why each case was flagged, override recommendations, and inspect plain-English risk drivers.",
    },
    {
      selector: '[data-tour="tour-doctor-pii"]',
      title: "Privacy & Mock FHIR Export",
      description:
        "Notice Aadhaar/phone redaction via our privacy scrubber and ABDM-aligned structured export previews.",
    },
    {
      selector: '[data-tour="tour-trace-panel"]',
      title: "Auditable AI Pipeline",
      description:
        "Every assessment logs exact validation, deferral threshold, and latency steps in plain view.",
    },
  ],
  seller: [
    {
      selector: '[data-tour="tour-what-is-this"]',
      title: "Ethical Shop Pricing (PriceMind)",
      description:
        "Reacts to Diwali demand surges and expiring stock without ever breaching India's legal Maximum Retail Price (MRP).",
    },
    {
      selector: '[data-tour="tour-seller-controls"]',
      title: "Simulate Demand & Margin",
      description:
        "Move Cost, MRP Cap, Demand Index, and Stock Left to compare raw AI quotes against legally clamped store prices.",
    },
    {
      selector: '[data-tour="tour-seller-guardrail"]',
      title: "Steel Legal Guardrails",
      description:
        "Even if an RL agent recommends ₹1,650, the MRP guardrail clamps it to legal bounds and blocks pincode discrimination.",
    },
    {
      selector: '[data-tour="tour-trace-panel"]',
      title: "Full Pricing Audit Trail",
      description:
        "See demand elasticity, CQL/SAC policy selection, MRP clamp status, and shadow telemetry step by step.",
    },
  ],
  lab: [
    {
      selector: '[data-tour="tour-what-is-this"]',
      title: "Diagnostic Lab Slot Balancing",
      description:
        "Encourages patients to pick empty afternoon slots with fair discounts while smoothing morning crowd bottlenecks.",
    },
    {
      selector: '[data-tour="tour-lab-controls"]',
      title: "Afternoon & Reagent Expiry",
      description:
        "Lower slot crowding or reagent days remaining to watch afternoon discounts activate automatically.",
    },
    {
      selector: '[data-tour="tour-lab-healthban"]',
      title: "Hard Ethical Boundary",
      description:
        "A strict safety rule forbids changing lab test prices based on patient sickness or clinical urgency (HTTP 422 enforced).",
    },
    {
      selector: '[data-tour="tour-trace-panel"]',
      title: "Pricing Transparency",
      description:
        "Verify why a discount applied—purely operational capacity and kit expiry, zero health-based discrimination.",
    },
  ],
};

export interface GuideContextValue {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  viewMode: ViewMode;
  setViewMode: (mode: ViewMode) => void;
  eli12: boolean;
  setEli12: (value: boolean) => void;
  checklist: Record<ChecklistItemId, boolean>;
  markChecklistItem: (id: ChecklistItemId) => void;
  resetChecklist: () => void;
  showOnboarding: boolean;
  setShowOnboarding: (open: boolean) => void;
  dismissOnboarding: () => void;
  startRoleTour: (role: TourRole) => void;
  activeTourRole: TourRole | null;
}

const noop = () => {};

const DEFAULT_GUIDE_CONTEXT: GuideContextValue = {
  locale: "en",
  setLocale: noop,
  viewMode: "simple",
  setViewMode: noop,
  eli12: false,
  setEli12: noop,
  checklist: DEFAULT_CHECKLIST,
  markChecklistItem: noop,
  resetChecklist: noop,
  showOnboarding: false,
  setShowOnboarding: noop,
  dismissOnboarding: noop,
  startRoleTour: noop,
  activeTourRole: null,
};

const GuideContext = createContext<GuideContextValue>(DEFAULT_GUIDE_CONTEXT);

export function useGuide(): GuideContextValue {
  return useContext(GuideContext);
}

export function GuideProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  const [locale, setLocaleState] = useState<Locale>("en");
  const [viewMode, setViewModeState] = useState<ViewMode>("simple");
  const [eli12, setEli12State] = useState<boolean>(false);
  const [checklist, setChecklist] = useState<Record<ChecklistItemId, boolean>>(DEFAULT_CHECKLIST);
  const [showOnboarding, setShowOnboarding] = useState<boolean>(false);
  const [activeTourRole, setActiveTourRole] = useState<TourRole | null>(null);
  const [hydrated, setHydrated] = useState<boolean>(false);

  // Restore saved preferences cleanly after client hydration
  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as Partial<StoredGuideState>;
        if (parsed.locale) setLocaleState(parsed.locale);
        if (parsed.viewMode) setViewModeState(parsed.viewMode);
        if (typeof parsed.eli12 === "boolean") setEli12State(parsed.eli12);
        if (parsed.checklist) {
          setChecklist({ ...DEFAULT_CHECKLIST, ...parsed.checklist });
        }
        if (!parsed.onboarded) {
          setShowOnboarding(true);
        }
      } else {
        setShowOnboarding(true);
      }
    } catch {
      // Ignore storage access failures cleanly
    } finally {
      setHydrated(true);
    }
  }, []);

  const persistState = useCallback(
    (patch: Partial<StoredGuideState>) => {
      if (!hydrated) return;
      try {
        const raw = window.localStorage.getItem(STORAGE_KEY);
        const current: Partial<StoredGuideState> = raw ? (JSON.parse(raw) as Partial<StoredGuideState>) : {};
        window.localStorage.setItem(
          STORAGE_KEY,
          JSON.stringify({
            locale,
            viewMode,
            eli12,
            onboarded: !showOnboarding,
            checklist,
            ...current,
            ...patch,
          })
        );
      } catch {
        // Ignore storage write errors
      }
    },
    [checklist, eli12, hydrated, locale, showOnboarding, viewMode]
  );

  const setLocale = useCallback(
    (next: Locale) => {
      setLocaleState(next);
      persistState({ locale: next });
    },
    [persistState]
  );

  const setViewMode = useCallback(
    (next: ViewMode) => {
      setViewModeState(next);
      persistState({ viewMode: next });
    },
    [persistState]
  );

  const setEli12 = useCallback(
    (next: boolean) => {
      setEli12State(next);
      persistState({ eli12: next });
    },
    [persistState]
  );

  const markChecklistItem = useCallback(
    (id: ChecklistItemId) => {
      setChecklist((prev) => {
        if (prev[id]) return prev;
        const next = { ...prev, [id]: true };
        persistState({ checklist: next });
        return next;
      });
    },
    [persistState]
  );

  const resetChecklist = useCallback(() => {
    setChecklist(DEFAULT_CHECKLIST);
    persistState({ checklist: DEFAULT_CHECKLIST });
  }, [persistState]);

  const dismissOnboarding = useCallback(() => {
    setShowOnboarding(false);
    persistState({ onboarded: true });
  }, [persistState]);

  const launchDriverForRole = useCallback((role: TourRole) => {
    if (typeof window === "undefined") return;
    const rawSteps = TOUR_STEPS[role] ?? TOUR_STEPS.overview;
    const resolved = rawSteps
      .filter((s) => document.querySelector(s.selector) !== null)
      .map((s) => ({
        element: s.selector,
        popover: {
          title: s.title,
          description: s.description,
        },
      }));

    if (resolved.length === 0) return;

    setActiveTourRole(role);
    const drv = driver({
      showProgress: true,
      allowClose: true,
      nextBtnText: "Next ->",
      prevBtnText: "Back",
      doneBtnText: "Done",
      onDestroyed: () => {
        setActiveTourRole(null);
      },
      steps: resolved,
    });
    drv.drive();
  }, []);

  const startRoleTour = useCallback(
    (role: TourRole) => {
      setShowOnboarding(false);
      persistState({ onboarded: true });

      if (role === "overview") {
        if (pathname !== "/") {
          router.push("/?tour=overview");
          return;
        }
        window.setTimeout(() => launchDriverForRole("overview"), 120);
        return;
      }

      const targetUrl = `/workspace?tab=${role}&tour=${role}`;
      if (pathname === "/workspace") {
        router.replace(targetUrl);
        window.setTimeout(() => launchDriverForRole(role), 240);
      } else {
        router.push(targetUrl);
      }
    },
    [launchDriverForRole, pathname, persistState, router]
  );

  // Auto-launch tour when arriving via ?tour=<role>
  useEffect(() => {
    const tourParam = searchParams.get("tour") as TourRole | null;
    if (!tourParam || !TOUR_STEPS[tourParam]) return;
    const timer = window.setTimeout(() => {
      launchDriverForRole(tourParam);
    }, 260);
    return () => window.clearTimeout(timer);
  }, [launchDriverForRole, pathname, searchParams]);

  const value = useMemo<GuideContextValue>(
    () => ({
      locale,
      setLocale,
      viewMode,
      setViewMode,
      eli12,
      setEli12,
      checklist,
      markChecklistItem,
      resetChecklist,
      showOnboarding,
      setShowOnboarding,
      dismissOnboarding,
      startRoleTour,
      activeTourRole,
    }),
    [
      activeTourRole,
      checklist,
      dismissOnboarding,
      eli12,
      locale,
      markChecklistItem,
      resetChecklist,
      setEli12,
      setLocale,
      setViewMode,
      showOnboarding,
      startRoleTour,
      viewMode,
    ]
  );

  return <GuideContext.Provider value={value}>{children}</GuideContext.Provider>;
}
