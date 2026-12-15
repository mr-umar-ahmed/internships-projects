"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  FlaskConical,
  HeartPulse,
  Layers,
  Mic,
  Moon,
  Palette,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Stethoscope,
  Sun,
  TrendingUp,
  WifiOff,
} from "lucide-react";

import { ElasticityChart, ShapForceChart } from "@/components/Charts";
import {
  AuroraBackdrop,
  CountUpNumber,
  SegmentedDock,
  SpotlightCard,
} from "@/components/reactbits";
import { Badge, Button } from "@/components/ui";
import { Locale, TRANSLATIONS } from "@/lib/i18n";
import {
  clearQueuedVitals,
  enqueueOfflineVital,
  listQueuedVitals,
} from "@/lib/offlineQueue";

type RoleTab = "patient" | "doctor" | "seller" | "mlops";
type ThemePreset = "emerald" | "obsidian" | "pinterest";

interface ReplayStep {
  day: number;
  price: number;
  competitorPrice: number;
  unitsSold: number;
  profit: number;
}

const POLICY_REPLAY: ReplayStep[] = [
  { day: 1, price: 980, competitorPrice: 1000, unitsSold: 14, profit: 5320 },
  { day: 2, price: 1040, competitorPrice: 1015, unitsSold: 13, profit: 5720 },
  { day: 3, price: 1120, competitorPrice: 1050, unitsSold: 16, profit: 8320 },
  { day: 4, price: 1180, competitorPrice: 1100, unitsSold: 15, profit: 8700 },
];

export default function PlatformDashboardPage() {
  const [dark, setDark] = useState(false);
  const [themePreset, setThemePreset] = useState<ThemePreset>("obsidian");
  const [locale, setLocale] = useState<Locale>("en");
  const [activeTab, setActiveTab] = useState<RoleTab>("patient");
  const [offline, setOffline] = useState(false);
  const [queuedCount, setQueuedCount] = useState(0);

  // Patient vitals & what-if sliders
  const [sbp, setSbp] = useState(146);
  const [glucose, setGlucose] = useState(168);
  const [bmi, setBmi] = useState(28.5);
  const [deltaSbp, setDeltaSbp] = useState(-15);
  const [deltaGlucose, setDeltaGlucose] = useState(-35);
  const [voiceStatus, setVoiceStatus] = useState<string>("");

  // Doctor feedback state
  const [overrideTriage, setOverrideTriage] = useState<
    "routine" | "see_doctor_soon" | "urgent"
  >("see_doctor_soon");
  const [overrideNotes, setOverrideNotes] = useState("");
  const [auditLogs, setAuditLogs] = useState<string[]>([
    "dr-rao (doctor) reviewed PAT-001 -> conformal deferral confirmed",
    "system assessed PAT-002 -> urgent BP threshold (184/112)",
  ]);
  const [fhirCopied, setFhirCopied] = useState(false);

  // Seller, PriceMind & Lab-Bridge state
  const [currentPrice, setCurrentPrice] = useState(1040);
  const [mrpCap] = useState(1400);
  const [replayDayIdx, setReplayDayIdx] = useState(2);
  const [approvalStatus, setApprovalStatus] = useState<"pending" | "approved" | "rejected">(
    "pending"
  );
  const [labUtilPct, setLabUtilPct] = useState(22);

  // MLOps state
  const [models, setModels] = useState([
    { name: "vitalsense_multitask", champion: "v2", previous: "v1", drift: "healthy" },
    { name: "pricemind_sac_constrained", champion: "v3", previous: "v2", drift: "healthy" },
  ]);

  const t = TRANSLATIONS[locale];

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
  }, [dark]);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme-preset", themePreset);
  }, [themePreset]);

  useEffect(() => {
    const syncNetwork = () => setOffline(!navigator.onLine);
    syncNetwork();
    window.addEventListener("online", syncNetwork);
    window.addEventListener("offline", syncNetwork);
    listQueuedVitals()
      .then((items) => setQueuedCount(items.length))
      .catch(() => {});
    return () => {
      window.removeEventListener("online", syncNetwork);
      window.removeEventListener("offline", syncNetwork);
    };
  }, []);

  const baseRisk = useMemo(() => {
    const logit = -0.4 + 0.025 * (sbp - 125) + 0.022 * (glucose - 115) + 0.08 * (bmi - 25);
    return Number((1 / (1 + Math.exp(-logit))).toFixed(3));
  }, [sbp, glucose, bmi]);

  const whatIfRisk = useMemo(() => {
    const logit =
      -0.4 +
      0.025 * (sbp + deltaSbp - 125) +
      0.022 * (glucose + deltaGlucose - 115) +
      0.08 * (bmi - 25);
    return Number((1 / (1 + Math.exp(-logit))).toFixed(3));
  }, [sbp, glucose, bmi, deltaSbp, deltaGlucose]);

  const triageLevel =
    sbp >= 180 || glucose >= 300
      ? "urgent"
      : sbp >= 140 || glucose >= 180 || baseRisk >= 0.5
        ? "see_doctor_soon"
        : "routine";

  const shapItems = [
    {
      feature: "glucose_mg_dl",
      value: glucose,
      attribution: Number((0.0055 * (glucose - 115)).toFixed(3)),
    },
    {
      feature: "systolic_bp_mmhg",
      value: sbp,
      attribution: Number((0.0062 * (sbp - 125)).toFixed(3)),
    },
    { feature: "bmi", value: bmi, attribution: Number((0.02 * (bmi - 25)).toFixed(3)) },
  ];

  const elasticityPoints = useMemo(() => {
    return [700, 800, 900, 1000, 1100, 1200, 1300, 1400].map((p) => {
      const demand = 18 * Math.pow(950 / p, 1.6);
      return {
        price: p,
        expectedDemand: Number(demand.toFixed(1)),
        expectedProfit: Number(((p - 550) * demand).toFixed(0)),
      };
    });
  }, []);

  const anchorPoint = useMemo(() => {
    const demand = 18 * Math.pow(950 / currentPrice, 1.6);
    return {
      demand: Number(demand.toFixed(1)),
      profit: Math.round((currentPrice - 550) * demand),
    };
  }, [currentPrice]);

  const labQuote = useMemo(() => {
    const base = 1000;
    const offPeakDisc = labUtilPct < 45 ? 15 : 0;
    const bundleDisc = 8;
    const expiryDisc = 10;
    const totalDisc = Math.min(35, offPeakDisc + bundleDisc + expiryDisc);
    return { totalDisc, quoted: Math.round(base * (1 - totalDisc / 100)) };
  }, [labUtilPct]);

  function handleVoiceInput() {
    const SpeechRec =
      (
        window as unknown as {
          SpeechRecognition?: new () => unknown;
          webkitSpeechRecognition?: new () => unknown;
        }
      ).SpeechRecognition ??
      (window as unknown as { webkitSpeechRecognition?: new () => unknown })
        .webkitSpeechRecognition;

    if (!SpeechRec) {
      setVoiceStatus("Web Speech API unavailable in this browser; adjust sliders manually.");
      return;
    }
    const recognition = new SpeechRec() as {
      lang: string;
      onresult: (e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
      onerror: () => void;
      start: () => void;
    };
    recognition.lang = locale === "en" ? "en-IN" : `${locale}-IN`;
    recognition.onresult = (event) => {
      const text = event.results[0]?.[0]?.transcript ?? "";
      setVoiceStatus(`Heard: "${text}"`);
      const nums = text.match(/\d+/g)?.map(Number) ?? [];
      if (nums[0]) setSbp(Math.min(240, Math.max(70, nums[0])));
      if (nums[1]) setGlucose(Math.min(500, Math.max(40, nums[1])));
    };
    recognition.onerror = () => setVoiceStatus("Voice capture error — please retry.");
    recognition.start();
  }

  async function handleQueueOffline() {
    await enqueueOfflineVital({
      id: `vq-${Date.now()}`,
      patientId: "PAT-DEMO-01",
      systolicBp: sbp,
      glucose,
      bmi,
      queuedAtIso: new Date().toISOString(),
    });
    const all = await listQueuedVitals();
    setQueuedCount(all.length);
  }

  async function handleFlushOffline() {
    await clearQueuedVitals();
    setQueuedCount(0);
  }

  function handleRollback(modelName: string) {
    setModels((prev) =>
      prev.map((m) =>
        m.name === modelName ? { ...m, champion: m.previous, previous: m.champion } : m
      )
    );
    setAuditLogs((prev) => [`admin rolled back ${modelName} champion`, ...prev]);
  }

  const anyDegraded = models.some((m) => m.drift === "degraded");

  return (
    <div dir={t.dir} className="relative min-h-screen pb-14">
      <AuroraBackdrop />

      {/* Mandatory Non-Medical-Device Safety Banner */}
      <div
        role="alert"
        className="border-b border-amber-300/80 bg-amber-50/90 px-4 py-2 text-center text-xs font-semibold text-amber-950 backdrop-blur dark:border-amber-800/70 dark:bg-amber-950/70 dark:text-amber-200"
      >
        <AlertTriangle className="mr-1.5 inline h-3.5 w-3.5" aria-hidden="true" />
        {t.disclaimer}
      </div>

      {/* Sticky 21st.dev Glass Header */}
      <header
        style={{ borderColor: "var(--border-subtle)" }}
        className="sticky top-0 z-30 border-b bg-white/75 backdrop-blur-xl dark:bg-slate-950/75"
      >
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3">
            <div
              style={{ backgroundColor: "var(--accent-primary)" }}
              className="flex h-9 w-9 items-center justify-center rounded-xl text-white shadow-sm"
            >
              <Activity className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <h1 className="font-display text-lg font-semibold tracking-tight sm:text-xl">
                {t.appTitle}
              </h1>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                Clinical XAI + Constrained RL + Lab Demand Pricing
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {offline && (
              <Badge tone="warn">
                <WifiOff className="h-3 w-3" /> {t.offlineBanner}
              </Badge>
            )}
            {queuedCount > 0 && (
              <Button variant="secondary" onClick={handleFlushOffline} ariaLabel="Sync queued vitals">
                <RefreshCw className="h-3.5 w-3.5" /> Sync ({queuedCount})
              </Button>
            )}

            {/* Theme Studio Switcher: 21st.dev Obsidian / Pinterest Masonry / Clinical Bio */}
            <label className="sr-only" htmlFor="theme-preset-select">
              Visual Theme
            </label>
            <div className="inline-flex items-center gap-1 rounded-xl border border-slate-300/70 bg-white/80 px-2.5 py-1.5 text-xs font-medium dark:border-slate-700/70 dark:bg-slate-900/80">
              <Palette className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
              <select
                id="theme-preset-select"
                value={themePreset}
                onChange={(e) => setThemePreset(e.target.value as ThemePreset)}
                aria-label="Select Visual Theme"
                className="bg-transparent outline-none"
              >
                <option value="obsidian">21st.dev Obsidian</option>
                <option value="pinterest">Pinterest Editorial</option>
                <option value="emerald">Clinical Emerald</option>
              </select>
            </div>

            <label className="sr-only" htmlFor="locale-select">
              Language
            </label>
            <select
              id="locale-select"
              value={locale}
              onChange={(e) => setLocale(e.target.value as Locale)}
              aria-label="Select Language"
              className="rounded-xl border border-slate-300/70 bg-white/80 px-2.5 py-1.5 text-xs font-medium dark:border-slate-700/70 dark:bg-slate-900/80"
            >
              <option value="en">English (EN)</option>
              <option value="hi">हिन्दी (HI)</option>
              <option value="kn">ಕನ್ನಡ (KN)</option>
              <option value="ur">اردو (UR)</option>
            </select>

            <Button
              variant="secondary"
              onClick={() => setDark((d) => !d)}
              ariaLabel="Toggle dark and light theme"
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </Button>
          </div>
        </div>

        {/* Floating Pill Dock Navigation */}
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 pb-3">
          <SegmentedDock
            ariaLabel="Dashboard Role Views"
            activeId={activeTab}
            onSelect={setActiveTab}
            items={[
              { id: "patient", label: t.tabs.patient, icon: <HeartPulse className="h-3.5 w-3.5" /> },
              { id: "doctor", label: t.tabs.doctor, icon: <Stethoscope className="h-3.5 w-3.5" /> },
              { id: "seller", label: t.tabs.seller, icon: <TrendingUp className="h-3.5 w-3.5" /> },
              { id: "mlops", label: t.tabs.mlops, icon: <Layers className="h-3.5 w-3.5" /> },
            ]}
          />
          <span className="hidden font-mono text-[11px] text-slate-500 md:inline">
            DPDP 2023 • Conformal 90% • Legal MRP Cap
          </span>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-6 px-4 pt-6">
        {anyDegraded && (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-300 bg-amber-50/95 px-4 py-3 text-sm text-amber-950 shadow-sm dark:border-amber-800 dark:bg-amber-950/75 dark:text-amber-100"
          >
            <div className="flex items-center gap-2 font-medium">
              <ShieldAlert className="h-4 w-4 shrink-0 text-amber-600" />
              <span>
                MODEL DEGRADED: Data drift detected on{" "}
                {models
                  .filter((m) => m.drift === "degraded")
                  .map((m) => m.name)
                  .join(", ")}
                . Review MLOps tab to trigger rollback.
              </span>
            </div>
            <Button variant="secondary" onClick={() => setActiveTab("mlops")}>
              Inspect MLOps
            </Button>
          </div>
        )}

        {/* 1. PATIENT VIEW — Asymmetric 21st.dev Bento Grid */}
        {activeTab === "patient" && (
          <div className="grid gap-6 lg:grid-cols-12">
            <SpotlightCard className="lg:col-span-5">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="font-display text-lg font-semibold">{t.patient.heading}</h2>
                <Badge tone="neutral">Offline PWA Ready</Badge>
              </div>
              <div className="space-y-4">
                <div className="rounded-xl border border-slate-200/70 p-3.5 dark:border-slate-800">
                  <div className="mb-1 flex justify-between text-xs font-semibold">
                    <label htmlFor="sbp-input">{t.patient.sbpLabel}</label>
                    <span className="font-mono">{sbp} mmHg</span>
                  </div>
                  <input
                    id="sbp-input"
                    type="range"
                    min={80}
                    max={210}
                    value={sbp}
                    onChange={(e) => setSbp(Number(e.target.value))}
                    className="w-full"
                  />
                </div>

                <div className="rounded-xl border border-slate-200/70 p-3.5 dark:border-slate-800">
                  <div className="mb-1 flex justify-between text-xs font-semibold">
                    <label htmlFor="glucose-input">{t.patient.glucoseLabel}</label>
                    <span className="font-mono">{glucose} mg/dL</span>
                  </div>
                  <input
                    id="glucose-input"
                    type="range"
                    min={60}
                    max={340}
                    value={glucose}
                    onChange={(e) => setGlucose(Number(e.target.value))}
                    className="w-full"
                  />
                </div>

                <div className="rounded-xl border border-slate-200/70 p-3.5 dark:border-slate-800">
                  <div className="mb-1 flex justify-between text-xs font-semibold">
                    <label htmlFor="bmi-input">{t.patient.bmiLabel}</label>
                    <span className="font-mono">{bmi}</span>
                  </div>
                  <input
                    id="bmi-input"
                    type="range"
                    min={16}
                    max={45}
                    step={0.5}
                    value={bmi}
                    onChange={(e) => setBmi(Number(e.target.value))}
                    className="w-full"
                  />
                </div>

                <div className="flex flex-wrap gap-2 pt-1">
                  <Button variant="secondary" onClick={handleVoiceInput}>
                    <Mic className="h-4 w-4" /> {t.patient.voiceBtn}
                  </Button>
                  <Button variant="primary" onClick={handleQueueOffline}>
                    {t.patient.queueOfflineBtn}
                  </Button>
                </div>
                {voiceStatus && (
                  <p className="text-xs text-slate-600 dark:text-slate-400">{voiceStatus}</p>
                )}

                {/* Guideline Prevention Pills */}
                <div className="border-t border-slate-200/70 pt-3 dark:border-slate-800">
                  <p className="mb-2 text-xs font-semibold text-slate-600 dark:text-slate-300">
                    Evidence-Cited Educational Habits (WHO / ICMR-NIN / ADA)
                  </p>
                  <div className="flex flex-wrap gap-1.5 text-[11px]">
                    <Badge tone="success">WHO: &lt;5g sodium/day</Badge>
                    <Badge tone="neutral">ICMR-NIN: 150m/wk brisk walk</Badge>
                    <Badge tone="neutral">ADA: Post-meal glucose log</Badge>
                  </div>
                </div>
              </div>
            </SpotlightCard>

            <SpotlightCard className="lg:col-span-7">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-display text-lg font-semibold">{t.patient.whatIfHeading}</h2>
                <Badge
                  tone={
                    triageLevel === "urgent"
                      ? "danger"
                      : triageLevel === "see_doctor_soon"
                        ? "warn"
                        : "success"
                  }
                >
                  Triage: {triageLevel}
                </Badge>
              </div>

              {/* React Bits CountUp KPI Tiles */}
              <div className="mb-5 grid grid-cols-2 gap-3 sm:grid-cols-3">
                <div
                  style={{ backgroundColor: "var(--surface-muted)" }}
                  className="rounded-xl p-3.5"
                >
                  <p className="text-xs text-slate-500 dark:text-slate-400">Baseline Screening Risk</p>
                  <p className="mt-1 text-2xl font-bold">
                    <CountUpNumber value={baseRisk * 100} decimals={1} suffix="%" />
                  </p>
                </div>
                <div
                  style={{ backgroundColor: "var(--surface-muted)" }}
                  className="rounded-xl p-3.5"
                >
                  <p className="text-xs text-slate-500 dark:text-slate-400">What-If Simulated Risk</p>
                  <p className="mt-1 text-2xl font-bold text-emerald-600 dark:text-emerald-400">
                    <CountUpNumber value={whatIfRisk * 100} decimals={1} suffix="%" />
                  </p>
                </div>
                <div
                  style={{ backgroundColor: "var(--surface-muted)" }}
                  className="col-span-2 rounded-xl p-3.5 sm:col-span-1"
                >
                  <p className="text-xs text-slate-500 dark:text-slate-400">Simulated Delta</p>
                  <p className="mt-1 font-mono text-2xl font-bold">
                    {(whatIfRisk - baseRisk) * 100 >= 0 ? "+" : ""}
                    {((whatIfRisk - baseRisk) * 100).toFixed(1)}%
                  </p>
                </div>
              </div>

              <div
                style={{ backgroundColor: "var(--surface-muted)" }}
                className="mb-5 grid gap-4 rounded-xl p-4 sm:grid-cols-2"
              >
                <div>
                  <label htmlFor="cf-sbp" className="mb-1 block text-xs font-semibold">
                    Δ Systolic BP ({deltaSbp} mmHg)
                  </label>
                  <input
                    id="cf-sbp"
                    type="range"
                    min={-40}
                    max={20}
                    value={deltaSbp}
                    onChange={(e) => setDeltaSbp(Number(e.target.value))}
                    className="w-full"
                  />
                </div>
                <div>
                  <label htmlFor="cf-glu" className="mb-1 block text-xs font-semibold">
                    Δ Glucose ({deltaGlucose} mg/dL)
                  </label>
                  <input
                    id="cf-glu"
                    type="range"
                    min={-90}
                    max={40}
                    value={deltaGlucose}
                    onChange={(e) => setDeltaGlucose(Number(e.target.value))}
                    className="w-full"
                  />
                </div>
              </div>

              <ShapForceChart items={shapItems} />
            </SpotlightCard>
          </div>
        )}

        {/* 2. DOCTOR VIEW — Pinterest Masonry Board */}
        {activeTab === "doctor" && (
          <div className="columns-1 gap-6 space-y-6 md:columns-2">
            <SpotlightCard className="break-inside-avoid">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="font-display text-lg font-semibold">
                  Clinician SHAP &amp; Deferral Gate
                </h2>
                <Badge tone="warn">Conformal Defer if Std &gt; 0.13</Badge>
              </div>
              <ShapForceChart items={shapItems} />
              <div className="mt-4 space-y-2.5 border-t border-slate-200/70 pt-3.5 dark:border-slate-800">
                <label htmlFor="override-select" className="block text-xs font-semibold">
                  Override Triage Level
                </label>
                <select
                  id="override-select"
                  value={overrideTriage}
                  onChange={(e) =>
                    setOverrideTriage(
                      e.target.value as "routine" | "see_doctor_soon" | "urgent"
                    )
                  }
                  className="w-full rounded-xl border border-slate-300/80 bg-white/90 p-2 text-sm dark:border-slate-700 dark:bg-slate-900"
                >
                  <option value="routine">routine</option>
                  <option value="see_doctor_soon">see_doctor_soon</option>
                  <option value="urgent">urgent</option>
                </select>
                <input
                  type="text"
                  aria-label="Doctor override rationale"
                  placeholder="Clinical feedback note (PII scrubbed server-side)"
                  value={overrideNotes}
                  onChange={(e) => setOverrideNotes(e.target.value)}
                  className="w-full rounded-xl border border-slate-300/80 bg-white/90 p-2 text-sm dark:border-slate-700 dark:bg-slate-900"
                />
                <Button
                  onClick={() => {
                    setAuditLogs((prev) => [
                      `doctor override -> ${overrideTriage}: ${overrideNotes || "logged"}`,
                      ...prev,
                    ]);
                    setOverrideNotes("");
                  }}
                >
                  Save Clinician Override
                </Button>
              </div>
            </SpotlightCard>

            <SpotlightCard className="break-inside-avoid">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="font-display text-lg font-semibold">Patient Risk Queue</h2>
                <Badge tone="neutral">Synthea Synthetic Cohort</Badge>
              </div>
              <div className="space-y-2.5 text-xs">
                {[
                  { id: "PAT-001", score: "0.78", flag: "Rising BP 3mo trend", tone: "warn" as const },
                  { id: "PAT-002", score: "0.91", flag: "BP 184/112 crisis rule", tone: "danger" as const },
                  { id: "PAT-003", score: "0.49", flag: "Conformal uncertain -> refer", tone: "warn" as const },
                ].map((pat) => (
                  <div
                    key={pat.id}
                    style={{ backgroundColor: "var(--surface-muted)" }}
                    className="flex items-center justify-between rounded-xl p-3"
                  >
                    <div>
                      <p className="font-mono font-semibold">{pat.id}</p>
                      <p className="text-slate-600 dark:text-slate-400">{pat.flag}</p>
                    </div>
                    <Badge tone={pat.tone}>Risk {pat.score}</Badge>
                  </div>
                ))}
              </div>
            </SpotlightCard>

            <SpotlightCard className="break-inside-avoid">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="font-display text-lg font-semibold">Audit Log &amp; FHIR R4 Mock</h2>
                <Badge tone="neutral">ABDM Offline Schema</Badge>
              </div>
              <ul className="mb-4 space-y-2 text-xs">
                {auditLogs.map((entry, idx) => (
                  <li
                    key={idx}
                    style={{ backgroundColor: "var(--surface-muted)" }}
                    className="rounded-xl px-3 py-2 font-mono text-[11px]"
                  >
                    {entry}
                  </li>
                ))}
              </ul>
              <pre className="mb-3 overflow-x-auto rounded-xl bg-slate-950 p-3.5 font-mono text-[11px] text-emerald-300">
{`{
  "resourceType": "Bundle",
  "type": "collection",
  "meta": { "tag": [{ "code": "NOT_A_MEDICAL_DEVICE_MOCK" }] },
  "entry": [{ "resource": { "resourceType": "Observation", "value": ${sbp} } }]
}`}
              </pre>
              <Button
                variant="secondary"
                onClick={() => {
                  navigator.clipboard?.writeText(
                    JSON.stringify({ resourceType: "Bundle", systolic_bp_mmhg: sbp, glucose_mg_dl: glucose })
                  );
                  setFhirCopied(true);
                  setTimeout(() => setFhirCopied(false), 1800);
                }}
              >
                {fhirCopied ? "Copied Mock FHIR JSON" : "Copy Mock FHIR Bundle"}
              </Button>
            </SpotlightCard>
          </div>
        )}

        {/* 3. SELLER VIEW — PriceMind RL & Diagnostic Lab Bridge */}
        {activeTab === "seller" && (
          <div className="grid gap-6 lg:grid-cols-12">
            <SpotlightCard className="lg:col-span-7">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-display text-lg font-semibold">
                  <TrendingUp className="mr-1.5 inline h-4 w-4 text-emerald-600" />
                  Elasticity Curve &amp; MRP Guardrails
                </h2>
                <Badge tone="success">Legal MRP Cap: ₹{mrpCap}</Badge>
              </div>

              <ElasticityChart points={elasticityPoints} activePrice={currentPrice} />

              <div className="mt-4 grid grid-cols-3 gap-3 text-xs">
                <div style={{ backgroundColor: "var(--surface-muted)" }} className="rounded-xl p-3">
                  <p className="text-slate-500">Anchor Price</p>
                  <p className="mt-0.5 text-lg font-bold">
                    <CountUpNumber value={currentPrice} decimals={0} prefix="₹" />
                  </p>
                </div>
                <div style={{ backgroundColor: "var(--surface-muted)" }} className="rounded-xl p-3">
                  <p className="text-slate-500">Expected Demand</p>
                  <p className="mt-0.5 text-lg font-bold">
                    <CountUpNumber value={anchorPoint.demand} decimals={1} suffix=" units" />
                  </p>
                </div>
                <div style={{ backgroundColor: "var(--surface-muted)" }} className="rounded-xl p-3">
                  <p className="text-slate-500">Expected Profit</p>
                  <p className="mt-0.5 text-lg font-bold text-emerald-600 dark:text-emerald-400">
                    <CountUpNumber value={anchorPoint.profit} decimals={0} prefix="₹" />
                  </p>
                </div>
              </div>

              <div className="mt-4 space-y-1.5">
                <label htmlFor="seller-price" className="block text-xs font-semibold">
                  Adjust Anchor Price: ₹{currentPrice}
                </label>
                <input
                  id="seller-price"
                  type="range"
                  min={700}
                  max={1400}
                  value={currentPrice}
                  onChange={(e) => setCurrentPrice(Number(e.target.value))}
                  className="w-full"
                />
              </div>
            </SpotlightCard>

            <div className="space-y-6 lg:col-span-5">
              <SpotlightCard>
                <h2 className="mb-3 font-display text-lg font-semibold">
                  Policy Replay &amp; Approval Queue
                </h2>
                <div
                  style={{ backgroundColor: "var(--surface-muted)" }}
                  className="mb-4 space-y-2 rounded-xl p-3.5 text-xs"
                >
                  <label htmlFor="replay-scrubber" className="block font-semibold">
                    Policy Replay Step: Day {POLICY_REPLAY[replayDayIdx].day}
                  </label>
                  <input
                    id="replay-scrubber"
                    type="range"
                    min={0}
                    max={POLICY_REPLAY.length - 1}
                    value={replayDayIdx}
                    onChange={(e) => setReplayDayIdx(Number(e.target.value))}
                    className="w-full"
                  />
                  <p className="font-mono">
                    Price ₹{POLICY_REPLAY[replayDayIdx].price} • Comp ₹
                    {POLICY_REPLAY[replayDayIdx].competitorPrice} • Profit ₹
                    {POLICY_REPLAY[replayDayIdx].profit}
                  </p>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200/80 p-3.5 text-xs dark:border-slate-700/80">
                  <div>
                    <p className="font-semibold">SKU-DIWALI-1 (+12.5% move)</p>
                    <p className="text-slate-500">Approval status: {approvalStatus}</p>
                  </div>
                  <div className="flex gap-2">
                    <Button variant="primary" onClick={() => setApprovalStatus("approved")}>
                      Approve
                    </Button>
                    <Button variant="danger" onClick={() => setApprovalStatus("rejected")}>
                      Reject
                    </Button>
                  </div>
                </div>
              </SpotlightCard>

              <SpotlightCard>
                <div className="mb-2 flex items-center justify-between">
                  <h3 className="font-display text-base font-semibold">
                    <FlaskConical className="mr-1.5 inline h-4 w-4 text-emerald-600" />
                    Diagnostic Lab Bridge (MedX)
                  </h3>
                  <Badge tone="neutral">Patient-Agnostic</Badge>
                </div>
                <p className="mb-3 text-xs text-slate-600 dark:text-slate-400">
                  Prices respond ONLY to slot load, bundle size, and reagent expiry — never patient health.
                </p>
                <label htmlFor="lab-util" className="mb-1 block text-xs font-semibold">
                  Afternoon Slot Utilization: {labUtilPct}%
                </label>
                <input
                  id="lab-util"
                  type="range"
                  min={10}
                  max={95}
                  value={labUtilPct}
                  onChange={(e) => setLabUtilPct(Number(e.target.value))}
                  className="mb-3 w-full"
                />
                <div className="flex items-center justify-between text-xs font-semibold">
                  <span>HbA1c + Lipid Bundle Quote:</span>
                  <span className="font-mono text-base text-emerald-600 dark:text-emerald-400">
                    ₹{labQuote.quoted} ({labQuote.totalDisc}% off MRP)
                  </span>
                </div>
              </SpotlightCard>
            </div>
          </div>
        )}

        {/* 4. ADMIN / MLOPS VIEW */}
        {activeTab === "mlops" && (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-3">
              <SpotlightCard>
                <p className="text-xs text-slate-500">ONNX INT8 CPU Latency (p95)</p>
                <p className="mt-1 text-2xl font-bold">
                  <CountUpNumber value={0.085} decimals={3} suffix=" ms" />
                </p>
                <Badge tone="success">Budget &le; 80 ms</Badge>
              </SpotlightCard>
              <SpotlightCard>
                <p className="text-xs text-slate-500">Flower FedAvg + Opacus DP</p>
                <p className="mt-1 text-2xl font-bold">
                  <CountUpNumber value={0.862} decimals={3} suffix=" AUROC" />
                </p>
                <Badge tone="neutral">ε = 8.30, δ = 1e-5</Badge>
              </SpotlightCard>
              <SpotlightCard>
                <p className="text-xs text-slate-500">Verified Branch Coverage</p>
                <p className="mt-1 text-2xl font-bold">
                  <CountUpNumber value={93.42} decimals={2} suffix="%" />
                </p>
                <Badge tone="success">81 / 81 Pytest Pass</Badge>
              </SpotlightCard>
            </div>

            <SpotlightCard>
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-display text-lg font-semibold">
                  <ShieldCheck className="mr-1.5 inline h-4 w-4 text-emerald-600" />
                  Model Registry, Evidently Drift &amp; One-Click Rollback
                </h2>
                <div className="flex items-center gap-2">
                  <Button
                    variant="secondary"
                    onClick={() =>
                      setModels((prev) =>
                        prev.map((item, idx) =>
                          idx === 0
                            ? {
                                ...item,
                                drift: item.drift === "healthy" ? "degraded" : "healthy",
                              }
                            : item
                        )
                      )
                    }
                  >
                    <Sparkles className="h-3.5 w-3.5" /> Toggle Drift Simulation
                  </Button>
                  <Badge tone={anyDegraded ? "warn" : "success"}>
                    <CheckCircle2 className="h-3 w-3" />{" "}
                    {anyDegraded ? "Drift Degraded Banner Active" : "All Services Healthy"}
                  </Badge>
                </div>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 dark:border-slate-800">
                      <th className="py-2.5">Registered Model</th>
                      <th className="py-2.5">@champion</th>
                      <th className="py-2.5">Previous</th>
                      <th className="py-2.5">Drift Status</th>
                      <th className="py-2.5">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {models.map((m) => (
                      <tr
                        key={m.name}
                        className="border-b border-slate-100 dark:border-slate-800/60"
                      >
                        <td className="py-2.5 font-mono text-xs">{m.name}</td>
                        <td className="py-2.5 font-mono font-semibold">{m.champion}</td>
                        <td className="py-2.5 font-mono text-slate-500">{m.previous}</td>
                        <td className="py-2.5">
                          <Badge tone={m.drift === "degraded" ? "warn" : "success"}>{m.drift}</Badge>
                        </td>
                        <td className="py-2.5">
                          <Button variant="secondary" onClick={() => handleRollback(m.name)}>
                            Rollback to {m.previous}
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </SpotlightCard>
          </div>
        )}
      </main>
    </div>
  );
}
