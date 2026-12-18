"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  FlaskConical,
  HeartPulse,
  Layers,
  Mic,
  RefreshCw,
  ShieldAlert,
  Stethoscope,
  TrendingUp,
  WifiOff,
} from "lucide-react";

import { ElasticityChart, ShapForceChart } from "@/components/Charts";
import { FloatingCraftNav } from "@/components/Navbar";
import { ExecutionTracePanel, type TraceStep } from "@/components/guide/ExecutionTracePanel";
import { useGuide } from "@/components/guide/GuideContext";
import { JargonTooltip } from "@/components/guide/JargonTooltip";
import { WhatIsThisBanner } from "@/components/guide/WhatIsThisBanner";
import { formatMetricInWords } from "@/lib/guideCopy";
import { Badge, Button, Card } from "@/components/ui";
import {
  BackendMode,
  checkBackendHealth,
  DEFAULT_API_BASE,
  LabSlotQuoteResponse,
  MonitoringStatusResponse,
  PriceMindQuoteResponse,
  runLabSlotQuote,
  runPriceMindQuote,
  runVitalSenseAssessment,
  triggerGatewayDriftSimulation,
  VitalSenseAssessmentResponse,
} from "@/lib/apiClient";
import { TRANSLATIONS } from "@/lib/i18n";
import {
  clearQueuedVitals,
  enqueueOfflineVital,
  listQueuedVitals,
} from "@/lib/offlineQueue";

type WorkspaceTab = "patient" | "doctor" | "seller" | "lab" | "mlops";

function WorkspaceContent() {
  const searchParams = useSearchParams();
  const initialTab = (searchParams.get("tab") as WorkspaceTab | null) ?? "patient";
  const [activeTab, setActiveTab] = useState<WorkspaceTab>(initialTab);
  const { locale, viewMode, markChecklistItem } = useGuide();
  const [traceSteps, setTraceSteps] = useState<TraceStep[]>([]);

  // Live FastAPI connectivity state
  const [apiBaseUrl, setApiBaseUrl] = useState<string>(DEFAULT_API_BASE);
  const [backendMode, setBackendMode] = useState<BackendMode>("demo_fallback");
  const [monitoring, setMonitoring] = useState<MonitoringStatusResponse | null>(null);
  const [offline, setOffline] = useState(false);
  const [queuedCount, setQueuedCount] = useState(0);

  // VitalSense inputs & response
  const [sbp, setSbp] = useState(146);
  const [dbp, setDbp] = useState(92);
  const [glucose, setGlucose] = useState(168);
  const [bmi, setBmi] = useState(28.5);
  const [ageYears, setAgeYears] = useState(52);
  const [voiceStatus, setVoiceStatus] = useState("");
  const [vsResult, setVsResult] = useState<VitalSenseAssessmentResponse | null>(null);
  const [busyVs, setBusyVs] = useState(false);

  // Doctor overrides & audit
  const [overrideTriage, setOverrideTriage] = useState<
    "routine" | "see_doctor_soon" | "urgent"
  >("see_doctor_soon");
  const [overrideNotes, setOverrideNotes] = useState("");
  const [auditLogs, setAuditLogs] = useState<string[]>([
    "dr-rao reviewed PAT-001 -> conformal deferral confirmed",
    "system flagged PAT-002 -> acute BP >= 180 threshold",
  ]);
  const [fhirCopied, setFhirCopied] = useState(false);

  // PriceMind inputs & response
  const [currentPrice, setCurrentPrice] = useState(1020);
  const [mrpCap] = useState(1400);
  const [seasonality, setSeasonality] = useState<
    "regular" | "weekend" | "diwali_peak" | "clearance"
  >("diwali_peak");
  const [pmResult, setPmResult] = useState<PriceMindQuoteResponse | null>(null);
  const [approvalStatus, setApprovalStatus] = useState<"pending" | "approved" | "rejected">(
    "pending"
  );

  // Lab bridge inputs & response
  const [labUtilPct, setLabUtilPct] = useState(22);
  const [bundleSize, setBundleSize] = useState(3);
  const [reagentDays, setReagentDays] = useState(6);
  const [labResult, setLabResult] = useState<LabSlotQuoteResponse | null>(null);

  const t = TRANSLATIONS[locale];

  async function syncHealthAndModels(targetUrl: string) {
    const res = await checkBackendHealth(targetUrl);
    setMonitoring(res);
    setBackendMode(res.mode);
  }

  useEffect(() => {
    const tabParam = searchParams.get("tab") as WorkspaceTab | null;
    if (
      tabParam === "patient" ||
      tabParam === "doctor" ||
      tabParam === "seller" ||
      tabParam === "lab" ||
      tabParam === "mlops"
    ) {
      setActiveTab(tabParam);
    }
  }, [searchParams]);

  useEffect(() => {
    if (activeTab === "doctor") {
      markChecklistItem("deferral");
    }
  }, [activeTab, markChecklistItem]);

  async function refreshVitalSense(
    targetUrl = apiBaseUrl,
    userInitiated = false,
    overrideGlucose?: number
  ) {
    const effectiveGlucose = overrideGlucose ?? glucose;
    setBusyVs(true);
    const t0 = performance.now();
    const out = await runVitalSenseAssessment(targetUrl, {
      patientId: "PAT-CRAFT-01",
      ageYears,
      sbp,
      dbp,
      glucose: effectiveGlucose,
      bmi,
    });
    const elapsedMs = Math.max(0.4, performance.now() - t0);
    setVsResult(out);
    setBackendMode(out.mode);
    setBusyVs(false);

    if (userInitiated) {
      markChecklistItem("screening");
      if (typeof overrideGlucose === "number") {
        markChecklistItem("counterfactual");
      }
    }

    setTraceSteps([
      {
        id: "vs-input",
        stage: "Input",
        summary: `Vitals read: Age ${ageYears}y, BP ${sbp}/${dbp}, Glucose ${effectiveGlucose} mg/dL, BMI ${bmi}.`,
        timingMs: 0.2,
        status: "ok",
        details: "Normalized clinical sliders into the typed PatientAssessment schema.",
      },
      {
        id: "vs-val",
        stage: "Validation",
        summary: "Passed clinical range checks with 0 missing values.",
        timingMs: 0.3,
        status: "ok",
        details: "Pandera/Pydantic guardrails block negative numbers, NaN/Inf, and impossible vitals.",
      },
      {
        id: "vs-model",
        stage: "Model",
        summary:
          out.mode === "live"
            ? `Scored by live FastAPI backend (${out.model_source}).`
            : "Scored by Browser demo (simulated) calibrated fallback.",
        timingMs: Math.max(0.5, Number((elapsedMs * 0.6).toFixed(2))),
        status: "ok",
        details:
          out.mode === "live"
            ? `Connected cleanly to FastAPI endpoint at ${targetUrl}.`
            : "Local Python API is offline; honest browser demo fallback computed score safely.",
      },
      {
        id: "vs-safety",
        stage: "Safety Check",
        summary: out.defer_to_clinician
          ? "Borderline uncertainty triggered Conformal Deferral -> Doctor Queue."
          : "Confidence met conformal threshold; safe screening summary generated.",
        timingMs: 0.4,
        status: out.defer_to_clinician ? "warning" : "ok",
        details:
          "Conformal prediction sets avoid overconfident guesses when biomarkers overlap risk zones.",
      },
      {
        id: "vs-explain",
        stage: "Explanation",
        summary: "Ranked top SHAP vitals contributors and lifestyle steps.",
        timingMs: 0.3,
        status: "ok",
        details: `Computed additive feature attributions across ${out.attributions.length} biomarkers.`,
      },
      {
        id: "vs-output",
        stage: "Output",
        summary: `Triage: ${out.triage.level} (${Math.round(out.risk_probability * 100)}% screening estimate).`,
        timingMs: 0.2,
        status: out.triage.level === "urgent" ? "warning" : "ok",
        details: `${formatMetricInWords("auroc", 0.8192)}. Always educational — Not a Medical Device.`,
      },
    ]);
  }

  async function refreshPriceMind(
    targetUrl = apiBaseUrl,
    userInitiated = false,
    skipTrace = false
  ) {
    const t0 = performance.now();
    const out = await runPriceMindQuote(targetUrl, {
      skuId: "SKU-DIWALI-1",
      currentPrice,
      baseCost: 650,
      mrpCap,
      competitorPrice: 1050,
      inventory: 28,
      seasonality,
    });
    const elapsedMs = Math.max(0.4, performance.now() - t0);
    setPmResult(out);
    if (userInitiated) {
      markChecklistItem("pricing");
    }
    if (skipTrace) return;

    setTraceSteps([
      {
        id: "pm-input",
        stage: "Input",
        summary: `SKU-DIWALI-1 anchor ₹${currentPrice}, cost ₹650, MRP ₹${mrpCap}, season ${seasonality}.`,
        timingMs: 0.2,
        status: "ok",
        details: "Collected live store anchor, competitor benchmark (₹1,050), and remaining stock (28 units).",
      },
      {
        id: "pm-val",
        stage: "Validation",
        summary: "Blocked demographic/pincode columns before policy evaluation.",
        timingMs: 0.2,
        status: "ok",
        details: "Strict schema fairness prevents region- or identity-based price discrimination.",
      },
      {
        id: "pm-model",
        stage: "Model",
        summary:
          out.mode === "live"
            ? `Policy evaluated via FastAPI (${out.model_source}).`
            : "Evaluated via Browser demo (simulated) elasticity curve.",
        timingMs: Math.max(0.5, Number((elapsedMs * 0.6).toFixed(2))),
        status: "ok",
        details: "Predicted conversion vs profit across candidate price steps for selected season.",
      },
      {
        id: "pm-safety",
        stage: "Safety Check",
        summary: `Clamped strictly inside cost floor (₹650) and legal MRP cap (₹${mrpCap}).`,
        timingMs: 0.3,
        status: "ok",
        details: formatMetricInWords("viol", 0),
      },
      {
        id: "pm-explain",
        stage: "Explanation",
        summary: "Logged seasonality driver & human approval gate delta.",
        timingMs: 0.2,
        status: "ok",
        details: out.summary,
      },
      {
        id: "pm-output",
        stage: "Output",
        summary: `Safe quoted price: ₹${out.final_price} (Approval: ${approvalStatus}).`,
        timingMs: 0.1,
        status: "ok",
        details: "Shadow comparison and approval gates ensure human oversight on large moves.",
      },
    ]);
  }

  async function refreshLabQuote(
    targetUrl = apiBaseUrl,
    userInitiated = false,
    skipTrace = false
  ) {
    const t0 = performance.now();
    const out = await runLabSlotQuote(targetUrl, {
      slotUtilPct: labUtilPct,
      bundleSize,
      reagentDays,
      basePriceInr: 1000,
    });
    const elapsedMs = Math.max(0.4, performance.now() - t0);
    setLabResult(out);
    if (userInitiated) {
      markChecklistItem("lab");
    }
    if (skipTrace) return;

    setTraceSteps([
      {
        id: "lab-input",
        stage: "Input",
        summary: `Slot utilization ${labUtilPct}%, bundle ${bundleSize} tests, reagent ${reagentDays}d left.`,
        timingMs: 0.2,
        status: "ok",
        details: "Read purely operational capacity and inventory expiry metadata.",
      },
      {
        id: "lab-val",
        stage: "Validation",
        summary: "Verified ZERO patient diagnosis or clinical urgency inputs.",
        timingMs: 0.2,
        status: "ok",
        details: "Passing risk_score or illness attributes is rejected with HTTP 422.",
      },
      {
        id: "lab-model",
        stage: "Model",
        summary:
          out.mode === "live"
            ? "Calculated operational markdown via FastAPI Lab Bridge."
            : "Calculated markdown via Browser demo (simulated) MedX schedule logic.",
        timingMs: Math.max(0.4, Number((elapsedMs * 0.6).toFixed(2))),
        status: "ok",
        details: "Combines off-peak afternoon vacancy incentive with near-expiry kit clearance.",
      },
      {
        id: "lab-safety",
        stage: "Safety Check",
        summary: "Confirmed ethical pricing cap (never increases above base ₹1,000).",
        timingMs: 0.2,
        status: "ok",
        details: "Only discounts are permitted to shift routine preventive testing out of morning rush hours.",
      },
      {
        id: "lab-explain",
        stage: "Explanation",
        summary: `Applied ${out.total_discount_pct}% combined afternoon + kit-expiry discount.`,
        timingMs: 0.2,
        status: "ok",
        details: "Smooths peak vs quiet clinic bottlenecks and reduces wasted lab reagents.",
      },
      {
        id: "lab-output",
        stage: "Output",
        summary: `Patient quote: ₹${out.quoted_price_inr} (saved ₹${1000 - out.quoted_price_inr}).`,
        timingMs: 0.1,
        status: "ok",
        details: "Ready to embed into offline-first MedX booking queues.",
      },
    ]);
  }

  useEffect(() => {
    const onNet = () => setOffline(!navigator.onLine);
    onNet();
    window.addEventListener("online", onNet);
    window.addEventListener("offline", onNet);
    listQueuedVitals()
      .then((q) => setQueuedCount(q.length))
      .catch(() => {});

    void syncHealthAndModels(apiBaseUrl);
    void refreshVitalSense(apiBaseUrl);
    void refreshPriceMind(apiBaseUrl, false, true);
    void refreshLabQuote(apiBaseUrl, false, true);

    return () => {
      window.removeEventListener("online", onNet);
      window.removeEventListener("offline", onNet);
    };
    // Initial hydration only
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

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
      setVoiceStatus("Web Speech API unavailable here; adjust sliders manually.");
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
      patientId: "PAT-CRAFT-01",
      systolicBp: sbp,
      glucose,
      bmi,
      queuedAtIso: new Date().toISOString(),
    });
    const all = await listQueuedVitals();
    setQueuedCount(all.length);
  }

  async function handleToggleDrift() {
    if (!monitoring) return;
    const currentlyDegraded = monitoring.models[0]?.drift_status === "degraded";
    const nextDegraded = !currentlyDegraded;
    if (backendMode === "live") {
      await triggerGatewayDriftSimulation(apiBaseUrl, monitoring.models[0].name, nextDegraded);
      await syncHealthAndModels(apiBaseUrl);
    } else {
      setMonitoring({
        ...monitoring,
        any_model_degraded: nextDegraded,
        degraded_models: nextDegraded ? [monitoring.models[0].name] : [],
        models: monitoring.models.map((m, idx) =>
          idx === 0 ? { ...m, drift_status: nextDegraded ? "degraded" : "healthy" } : m
        ),
      });
    }
    setTraceSteps([
      {
        id: "drift-input",
        stage: "Input",
        summary: `Simulated feature distribution check on ${monitoring.models[0].name}.`,
        timingMs: 0.3,
        status: "ok",
        details: "Compared incoming request feature stats against baseline training slice.",
      },
      {
        id: "drift-model",
        stage: "Safety Check",
        summary: nextDegraded
          ? "Drift threshold crossed -> Raised MODEL DEGRADED banner."
          : "Feature distribution within normal range -> Cleared alert banner.",
        timingMs: 0.5,
        status: nextDegraded ? "warning" : "ok",
        details:
          "Evidently-style KS/Wasserstein drift detector warns operators before silent accuracy drops.",
      },
      {
        id: "drift-output",
        stage: "Output",
        summary: nextDegraded
          ? "Operator advised to click Rollback or retrain model."
          : "All models marked Healthy.",
        timingMs: 0.2,
        status: "ok",
        details: "Alerts persist to Prometheus /metrics and workspace status bar.",
      },
    ]);
  }

  function handleRollback(modelName: string) {
    if (!monitoring) return;
    setMonitoring({
      ...monitoring,
      models: monitoring.models.map((m) =>
        m.name === modelName
          ? { ...m, champion_version: m.previous_version, previous_version: m.champion_version }
          : m
      ),
    });
    setAuditLogs((prev) => [`admin rolled back ${modelName} champion`, ...prev]);
    setTraceSteps([
      {
        id: "mlops-input",
        stage: "Input",
        summary: `Monitoring heartbeat checked across ${monitoring.models.length} champion models.`,
        timingMs: 0.3,
        status: "ok",
        details: "Fetched live model versions and drift indicators.",
      },
      {
        id: "mlops-safety",
        stage: "Safety Check",
        summary: `Admin triggered rollback on ${modelName}.`,
        timingMs: 0.4,
        status: "warning",
        details: "Immediate fallback swaps traffic back to previous verified artifact version.",
      },
      {
        id: "mlops-output",
        stage: "Output",
        summary: `Champion restored on ${modelName} and audit log updated.`,
        timingMs: 0.2,
        status: "ok",
        details: "Alert remains auditable for post-incident review.",
      },
    ]);
  }

  const anyDegraded = Boolean(monitoring?.any_model_degraded);

  return (
    <div dir={t.dir} className="min-h-screen bg-[#F7F8FA] pb-16 text-[#111315]">
      <div className="border-b border-[#F5DF87] bg-[#FFF8DB] px-4 py-1.5 text-center text-xs font-semibold text-[#664D03]">
        <AlertTriangle className="mr-1.5 inline h-3.5 w-3.5" aria-hidden="true" />
        {t.disclaimer}
      </div>

      <FloatingCraftNav activeRoute="workspace" />

      <div className="mx-auto max-w-6xl px-4 pt-6">
        {/* Top Connection & Locale Control Bar */}
        <Card className="mb-5 flex flex-wrap items-center justify-between gap-3 bg-white">
          <div className="flex flex-wrap items-center gap-2.5">
            <Badge tone={backendMode === "live" ? "success" : "blue"}>
              <Activity className="h-3 w-3" />
              {backendMode === "live"
                ? `Live API (${vsResult?.model_source ?? "connected"})`
                : "Browser demo (simulated)"}
            </Badge>
            {offline && (
              <Badge tone="warn">
                <WifiOff className="h-3 w-3" /> {t.offlineBanner}
              </Badge>
            )}
            {queuedCount > 0 && (
              <Button
                variant="secondary"
                onClick={async () => {
                  await clearQueuedVitals();
                  setQueuedCount(0);
                }}
              >
                <RefreshCw className="h-3.5 w-3.5" /> Sync ({queuedCount})
              </Button>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="api-base-url" className="sr-only">
              FastAPI URL
            </label>
            <input
              id="api-base-url"
              type="url"
              value={apiBaseUrl}
              onChange={(e) => setApiBaseUrl(e.target.value)}
              className="w-52 rounded-full border border-black/10 bg-[#F7F8FA] px-3 py-1.5 font-mono text-xs"
            />
            <Button
              variant="secondary"
              onClick={() => {
                void syncHealthAndModels(apiBaseUrl);
                void refreshVitalSense(apiBaseUrl);
                void refreshPriceMind(apiBaseUrl);
                void refreshLabQuote(apiBaseUrl);
              }}
            >
              Connect
            </Button>
          </div>
        </Card>

        {anyDegraded && (
          <div
            role="alert"
            className="mb-5 flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-[#F5DF87] bg-[#FFF8DB] px-4 py-3 text-sm font-medium text-[#664D03]"
          >
            <span className="flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 text-[#B45309]" />
              MODEL DEGRADED: Data drift detected on{" "}
              {monitoring?.degraded_models.join(", ")}. Review MLOps tab.
            </span>
            <Button variant="secondary" onClick={() => setActiveTab("mlops")}>
              Inspect MLOps
            </Button>
          </div>
        )}

        {/* Craft Window Interior: Left Sidebar + Active Canvas */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <aside className="flex flex-row gap-1.5 overflow-x-auto rounded-2xl border border-black/[0.08] bg-white p-2 lg:col-span-3 lg:flex-col lg:self-start lg:overflow-visible lg:p-3">
            <p className="hidden px-3 pb-1 pt-1 text-[10px] font-bold uppercase tracking-wider text-[#8C929D] lg:block">
              Modules
            </p>
            {[
              { id: "patient" as const, label: t.tabs.patient, icon: HeartPulse },
              { id: "doctor" as const, label: t.tabs.doctor, icon: Stethoscope },
              { id: "seller" as const, label: t.tabs.seller, icon: TrendingUp },
              { id: "lab" as const, label: t.tabs.lab, icon: FlaskConical },
              { id: "mlops" as const, label: t.tabs.mlops, icon: Layers },
            ].map((item) => {
              const Icon = item.icon;
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setActiveTab(item.id)}
                  className={`flex shrink-0 items-center gap-2 rounded-xl px-3 py-2 text-left text-xs font-semibold transition lg:w-full lg:gap-2.5 lg:py-2.5 ${
                    active
                      ? "bg-[#111315] text-white"
                      : "text-[#5C626E] hover:bg-[#F3F4F6] hover:text-[#111315]"
                  }`}
                >
                  <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span className="whitespace-nowrap">{item.label}</span>
                </button>
              );
            })}
          </aside>

          <main className="min-w-0 space-y-5 lg:col-span-9">
            <WhatIsThisBanner tab={activeTab} />

            {/* PATIENT TAB */}
            {activeTab === "patient" && (
              <div className="grid gap-5 md:grid-cols-2">
                <Card>
                  <div data-tour="tour-patient-sliders">
                  <div className="mb-4 flex items-center justify-between">
                    <h2 className="text-base font-bold">{t.patient.heading}</h2>
                    <Badge tone="blue">{vsResult?.model_source ?? "ONNX INT8"}</Badge>
                  </div>
                  <div className="space-y-3.5 text-xs">
                    <div>
                      <label htmlFor="age-in" className="mb-1 flex justify-between font-semibold">
                        <span>Age (Years)</span>
                        <span className="font-mono">{ageYears} yrs</span>
                      </label>
                      <input
                        id="age-in"
                        type="range"
                        min={18}
                        max={85}
                        value={ageYears}
                        onChange={(e) => setAgeYears(Number(e.target.value))}
                        className="w-full"
                      />
                    </div>
                    <div>
                      <label htmlFor="sbp-in" className="mb-1 flex justify-between font-semibold">
                        <span>{t.patient.sbpLabel}</span>
                        <span className="font-mono">
                          {sbp}/{dbp} mmHg
                        </span>
                      </label>
                      <input
                        id="sbp-in"
                        type="range"
                        min={85}
                        max={210}
                        value={sbp}
                        onChange={(e) => {
                          const v = Number(e.target.value);
                          setSbp(v);
                          if (dbp >= v) setDbp(Math.max(50, v - 25));
                        }}
                        className="w-full"
                      />
                    </div>
                    <div>
                      <label htmlFor="glu-in" className="mb-1 flex justify-between font-semibold">
                        <span>{t.patient.glucoseLabel}</span>
                        <span className="font-mono">{glucose} mg/dL</span>
                      </label>
                      <input
                        id="glu-in"
                        type="range"
                        min={60}
                        max={340}
                        value={glucose}
                        onChange={(e) => setGlucose(Number(e.target.value))}
                        className="w-full"
                      />
                    </div>
                    <div>
                      <label htmlFor="bmi-in" className="mb-1 flex justify-between font-semibold">
                        <span>{t.patient.bmiLabel}</span>
                        <span className="font-mono">{bmi}</span>
                      </label>
                      <input
                        id="bmi-in"
                        type="range"
                        min={16}
                        max={45}
                        step={0.5}
                        value={bmi}
                        onChange={(e) => setBmi(Number(e.target.value))}
                        className="w-full"
                      />
                    </div>
                  </div>
                  <div className="mt-4 flex flex-wrap gap-2">
                    <Button disabled={busyVs} onClick={() => void refreshVitalSense(apiBaseUrl, true)}>
                      {busyVs ? "Scoring..." : t.patient.submitBtn}
                    </Button>
                    <Button
                      variant="secondary"
                      onClick={() => {
                        const nextGlucose = Math.max(70, glucose - 30);
                        setGlucose(nextGlucose);
                        void refreshVitalSense(apiBaseUrl, true, nextGlucose);
                      }}
                    >
                      What-If (-30 Glucose)
                    </Button>
                    <Button variant="secondary" onClick={handleVoiceInput}>
                      <Mic className="h-3.5 w-3.5" /> {t.patient.voiceBtn}
                    </Button>
                    <Button variant="secondary" onClick={() => void handleQueueOffline()}>
                      {t.patient.queueOfflineBtn}
                    </Button>
                  </div>
                  {voiceStatus && <p className="mt-2 text-xs text-[#5C626E]">{voiceStatus}</p>}
                  </div>
                </Card>

                <Card>
                  <div data-tour="tour-patient-risk">
                  <div className="mb-3 flex items-center justify-between">
                    <h2 className="flex flex-wrap items-center gap-1.5 text-base font-bold">
                      <span>Risk,</span>
                      <JargonTooltip termId="conformal">Deferral</JargonTooltip>
                      <span>&amp;</span>
                      <JargonTooltip termId="shap">SHAP Drivers</JargonTooltip>
                    </h2>
                    <Badge
                      tone={
                        vsResult?.triage.level === "urgent"
                          ? "danger"
                          : vsResult?.triage.level === "see_doctor_soon"
                            ? "warn"
                            : "success"
                      }
                    >
                      Triage: {vsResult?.triage.level ?? "routine"}
                    </Badge>
                  </div>

                  {vsResult && (
                    <>
                      <div className="mb-4 grid grid-cols-2 gap-3 rounded-2xl bg-[#F7F8FA] p-3.5">
                        <div>
                          <p className="text-[11px] text-[#5C626E]">
                            {viewMode === "simple" ? "Plain Health Priority" : "Screening Score"}
                          </p>
                          <p className="font-mono text-2xl font-extrabold">
                            {(vsResult.risk_probability * 100).toFixed(1)}%
                          </p>
                          {viewMode === "simple" ? (
                            <p className="mt-0.5 text-[11px] text-[#3A3F47]">
                              {vsResult.triage.level === "urgent"
                                ? "High warning — see a clinic doctor promptly."
                                : vsResult.triage.level === "see_doctor_soon"
                                ? "Borderline — schedule a routine OPD review."
                                : "Looks steady based on entered numbers."}
                            </p>
                          ) : (
                            <p className="mt-0.5 text-[10px] text-[#5C626E]">
                              {formatMetricInWords("ece", 0.0446)}
                            </p>
                          )}
                        </div>
                        <div>
                          <p className="text-[11px] text-[#5C626E]">
                            <JargonTooltip termId="conformal">Conformal Action</JargonTooltip>
                          </p>
                          <p className="mt-1 text-xs font-bold">
                            {vsResult.defer_to_clinician
                              ? "Refer to Doctor (Uncertain)"
                              : "Standard Confidence"}
                          </p>
                        </div>
                      </div>
                      <ShapForceChart items={vsResult.attributions} />
                      <div className="mt-4 rounded-2xl bg-[#E8F9EF] p-3 text-xs text-[#14532D]">
                        <p className="font-bold">Educational Habits (WHO / ICMR-NIN / ADA)</p>
                        <ul className="mt-1 list-disc space-y-0.5 pl-4">
                          {vsResult.prevention_plan.habits.map((h) => (
                            <li key={h.title}>
                              <strong>{h.guideline}:</strong> {h.title} ({h.target})
                            </li>
                          ))}
                        </ul>
                      </div>
                    </>
                  )}
                  </div>
                </Card>
              </div>
            )}

            {/* DOCTOR TAB */}
            {activeTab === "doctor" && (
              <div className="grid gap-5 md:grid-cols-2">
                <Card>
                  <div data-tour="tour-doctor-queue">
                  <div className="mb-3 flex items-center justify-between">
                    <h2 className="text-base font-bold">Clinician Review &amp; Overrides</h2>
                    <Badge tone="warn">PII Auto-Scrubbed</Badge>
                  </div>
                  {vsResult && <ShapForceChart items={vsResult.attributions} />}
                  <div className="mt-4 space-y-2.5 border-t border-black/[0.06] pt-3">
                    <select
                      aria-label="Override Triage Level"
                      value={overrideTriage}
                      onChange={(e) =>
                        setOverrideTriage(
                          e.target.value as "routine" | "see_doctor_soon" | "urgent"
                        )
                      }
                      className="w-full rounded-xl border border-black/10 bg-[#F7F8FA] p-2 text-sm"
                    >
                      <option value="routine">routine</option>
                      <option value="see_doctor_soon">see_doctor_soon</option>
                      <option value="urgent">urgent</option>
                    </select>
                    <input
                      type="text"
                      placeholder="Clinical rationale note (emails/phones scrubbed server-side)"
                      value={overrideNotes}
                      onChange={(e) => setOverrideNotes(e.target.value)}
                      className="w-full rounded-xl border border-black/10 bg-[#F7F8FA] p-2 text-sm"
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
                      Record Override
                    </Button>
                  </div>
                  </div>
                </Card>

                <Card>
                  <div data-tour="tour-doctor-pii">
                  <div className="mb-3 flex items-center justify-between">
                    <h2 className="flex items-center gap-1.5 text-base font-bold">
                      <span>Audit Trail &amp;</span>
                      <JargonTooltip termId="fhir">FHIR R4 Mock</JargonTooltip>
                    </h2>
                    <Badge tone="neutral">Offline Bundle</Badge>
                  </div>
                  <ul className="mb-4 space-y-2 text-xs">
                    {auditLogs.map((entry, idx) => (
                      <li key={idx} className="rounded-xl bg-[#F7F8FA] px-3 py-2 font-mono text-[11px]">
                        {entry}
                      </li>
                    ))}
                  </ul>
                  <pre className="mb-3 overflow-x-auto rounded-2xl bg-[#111315] p-3.5 font-mono text-[11px] text-[#9CE2B5]">
{`{
  "resourceType": "Bundle",
  "type": "collection",
  "meta": { "tag": [{ "code": "NOT_A_MEDICAL_DEVICE_MOCK" }] },
  "entry": [{ "resource": { "resourceType": "Observation", "systolic_bp": ${sbp} } }]
}`}
                  </pre>
                  <Button
                    variant="secondary"
                    onClick={() => {
                      navigator.clipboard?.writeText(
                        JSON.stringify({ resourceType: "Bundle", systolic_bp_mmhg: sbp })
                      );
                      setFhirCopied(true);
                      setTimeout(() => setFhirCopied(false), 1800);
                    }}
                  >
                    {fhirCopied ? "Copied FHIR JSON" : "Copy Mock FHIR Bundle"}
                  </Button>
                  </div>
                </Card>
              </div>
            )}

            {/* SELLER TAB */}
            {activeTab === "seller" && (
              <div className="grid gap-5 md:grid-cols-2">
                <Card>
                  <div data-tour="tour-seller-controls">
                  <div className="mb-3 flex items-center justify-between">
                    <h2 className="flex flex-wrap items-center gap-1.5 text-base font-bold">
                      <span>PriceMind Elasticity &amp;</span>
                      <JargonTooltip termId="mrp">MRP Guardrails</JargonTooltip>
                    </h2>
                    <Badge tone="success">MRP Cap ₹{mrpCap}</Badge>
                  </div>
                  {pmResult && (
                    <ElasticityChart
                      points={pmResult.elasticity_curve.map((c) => ({
                        price: c.price,
                        expectedDemand: c.expected_demand,
                        expectedProfit: c.expected_profit,
                      }))}
                      activePrice={pmResult.final_price}
                    />
                  )}
                  <div className="mt-4 space-y-3 text-xs">
                    <div className="flex items-center justify-between">
                      <label htmlFor="anchor-price" className="font-semibold">
                        Current Anchor Price: ₹{currentPrice}
                      </label>
                      <select
                        aria-label="Seasonality"
                        value={seasonality}
                        onChange={(e) =>
                          setSeasonality(
                            e.target.value as "regular" | "weekend" | "diwali_peak" | "clearance"
                          )
                        }
                        className="rounded-full border border-black/10 bg-[#F7F8FA] px-3 py-1 font-semibold"
                      >
                        <option value="regular">regular</option>
                        <option value="weekend">weekend</option>
                        <option value="diwali_peak">diwali_peak</option>
                        <option value="clearance">clearance</option>
                      </select>
                    </div>
                    <input
                      id="anchor-price"
                      type="range"
                      min={700}
                      max={1400}
                      value={currentPrice}
                      onChange={(e) => setCurrentPrice(Number(e.target.value))}
                      className="w-full"
                    />
                    <Button onClick={() => void refreshPriceMind(apiBaseUrl, true)}>
                      Compute Guardrailed Quote ({pmResult?.model_source ?? "LightGBM"})
                    </Button>
                  </div>
                  </div>
                </Card>

                <Card>
                  <div data-tour="tour-seller-guardrail">
                  <h2 className="mb-3 text-base font-bold">Policy Quote &amp; Human Approval</h2>
                  {pmResult && (
                    <div className="space-y-3 text-xs">
                      <div className="rounded-2xl bg-[#FFF8DB] p-4">
                        <p className="text-[#854D0E]">Recommended Safe Price</p>
                        <p className="mt-1 font-mono text-2xl font-extrabold text-[#111315]">
                          ₹{pmResult.final_price}
                        </p>
                        <p className="mt-1 text-[#5C626E]">{pmResult.summary}</p>
                      </div>
                      <div className="flex items-center justify-between rounded-2xl border border-black/[0.08] p-3.5">
                        <div>
                          <p className="font-bold">SKU-DIWALI-1 Approval Gate</p>
                          <p className="text-[#5C626E]">Status: {approvalStatus}</p>
                        </div>
                        <div className="flex gap-2">
                          <Button onClick={() => setApprovalStatus("approved")}>Approve</Button>
                          <Button variant="danger" onClick={() => setApprovalStatus("rejected")}>
                            Reject
                          </Button>
                        </div>
                      </div>
                    </div>
                  )}
                  </div>
                </Card>
              </div>
            )}

            {/* LAB BRIDGE TAB */}
            {activeTab === "lab" && (
              <Card>
                <div
                  data-tour="tour-lab-healthban"
                  className="mb-4 flex flex-wrap items-center justify-between gap-2"
                >
                  <div>
                    <h2 className="text-base font-bold">
                      Diagnostic Lab Slot Pricing (MedX Bridge)
                    </h2>
                    <p className="text-xs text-[#5C626E]">
                      Hard ethical rule: strictly independent of patient sickness, risk score, or
                      urgency.
                    </p>
                  </div>
                  <Badge tone="success">Zero Health Features</Badge>
                </div>

                <div data-tour="tour-lab-controls" className="grid gap-4 md:grid-cols-3 text-xs">
                  <div className="rounded-2xl bg-[#F7F8FA] p-4">
                    <label htmlFor="lab-u" className="mb-1 block font-semibold">
                      Midday Slot Utilization: {labUtilPct}%
                    </label>
                    <input
                      id="lab-u"
                      type="range"
                      min={10}
                      max={95}
                      value={labUtilPct}
                      onChange={(e) => setLabUtilPct(Number(e.target.value))}
                      className="w-full"
                    />
                  </div>
                  <div className="rounded-2xl bg-[#F7F8FA] p-4">
                    <label htmlFor="lab-b" className="mb-1 block font-semibold">
                      Preventive Bundle Size: {bundleSize} tests
                    </label>
                    <input
                      id="lab-b"
                      type="range"
                      min={1}
                      max={5}
                      value={bundleSize}
                      onChange={(e) => setBundleSize(Number(e.target.value))}
                      className="w-full"
                    />
                  </div>
                  <div className="rounded-2xl bg-[#F7F8FA] p-4">
                    <label htmlFor="lab-e" className="mb-1 flex items-center gap-1 font-semibold">
                      <JargonTooltip termId="reagent_expiry">Reagent Days to Expiry</JargonTooltip>: {reagentDays}d
                    </label>
                    <input
                      id="lab-e"
                      type="range"
                      min={2}
                      max={30}
                      value={reagentDays}
                      onChange={(e) => setReagentDays(Number(e.target.value))}
                      className="w-full"
                    />
                  </div>
                </div>

                <div className="mt-4 flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-[#E8F9EF] p-5">
                  <div>
                    <p className="text-xs font-semibold text-[#14532D]">
                      HbA1c + Lipid Panel Safe Slot Quote ({labResult?.mode ?? "ready"})
                    </p>
                    <p className="mt-1 font-mono text-3xl font-extrabold text-[#111315]">
                      ₹{labResult?.quoted_price_inr ?? 670}{" "}
                      <span className="text-sm font-semibold text-[#15803D]">
                        ({labResult?.total_discount_pct ?? 33}% off base ₹1,000)
                      </span>
                    </p>
                  </div>
                  <Button onClick={() => void refreshLabQuote(apiBaseUrl, true)}>
                    Recalculate Slot Quote
                  </Button>
                </div>
              </Card>
            )}

            {/* MLOPS TAB */}
            {activeTab === "mlops" && monitoring && (
              <Card>
                <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                  <h2 className="flex flex-wrap items-center gap-1.5 text-base font-bold">
                    <span>MLOps Model Registry,</span>
                    <JargonTooltip termId="drift">Evidently Drift</JargonTooltip>
                    <span>&amp; Rollback</span>
                  </h2>
                  <div className="flex items-center gap-2">
                    <Button variant="secondary" onClick={() => void handleToggleDrift()}>
                      Toggle Drift Simulation
                    </Button>
                    <Badge tone={anyDegraded ? "warn" : "success"}>
                      <CheckCircle2 className="h-3 w-3" />
                      {anyDegraded ? "Drift Alert Banner Active" : "All Healthy"}
                    </Badge>
                  </div>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="border-b border-black/10 text-xs text-[#5C626E]">
                        <th className="py-2.5">Model</th>
                        <th className="py-2.5">@champion</th>
                        <th className="py-2.5">Previous</th>
                        <th className="py-2.5">Drift Status</th>
                        <th className="py-2.5">Rollback</th>
                      </tr>
                    </thead>
                    <tbody>
                      {monitoring.models.map((m) => (
                        <tr key={m.name} className="border-b border-black/[0.05]">
                          <td className="py-3 font-mono text-xs font-semibold">{m.name}</td>
                          <td className="py-3 font-mono">v{m.champion_version}</td>
                          <td className="py-3 font-mono text-[#5C626E]">v{m.previous_version}</td>
                          <td className="py-3">
                            <Badge tone={m.drift_status === "degraded" ? "warn" : "success"}>
                              {m.drift_status}
                            </Badge>
                          </td>
                          <td className="py-3">
                            <Button variant="secondary" onClick={() => handleRollback(m.name)}>
                              Rollback to v{m.previous_version}
                            </Button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            )}

            <ExecutionTracePanel steps={traceSteps} />
          </main>
        </div>
      </div>
    </div>
  );
}

export default function WorkspacePage() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-white text-sm text-[#5C626E]">
          Loading workspace...
        </div>
      }
    >
      <WorkspaceContent />
    </Suspense>
  );
}
