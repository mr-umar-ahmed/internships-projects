"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Mic,
  Moon,
  RefreshCw,
  ShieldCheck,
  Sun,
  TrendingUp,
  WifiOff,
} from "lucide-react";

import { ElasticityChart, ShapForceChart } from "@/components/Charts";
import { Badge, Button, Card } from "@/components/ui";
import { Locale, TRANSLATIONS } from "@/lib/i18n";
import {
  clearQueuedVitals,
  enqueueOfflineVital,
  listQueuedVitals,
} from "@/lib/offlineQueue";

type RoleTab = "patient" | "doctor" | "seller" | "mlops";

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
  const [overrideTriage, setOverrideTriage] = useState<"routine" | "see_doctor_soon" | "urgent">("see_doctor_soon");
  const [overrideNotes, setOverrideNotes] = useState("");
  const [auditLogs, setAuditLogs] = useState<string[]>([
    "dr-rao (doctor) reviewed PAT-001 -> conformal deferral confirmed",
    "system assessed PAT-002 -> urgent BP threshold (184/112)",
  ]);

  // Seller & PriceMind state
  const [currentPrice, setCurrentPrice] = useState(900);
  const [mrpCap] = useState(1400);
  const [replayDayIdx, setReplayDayIdx] = useState(2);
  const [approvalStatus, setApprovalStatus] = useState<"pending" | "approved" | "rejected">("pending");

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
    const syncNetwork = () => setOffline(!navigator.onLine);
    syncNetwork();
    window.addEventListener("online", syncNetwork);
    window.addEventListener("offline", syncNetwork);
    listQueuedVitals().then((items) => setQueuedCount(items.length)).catch(() => {});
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
    { feature: "glucose_mg_dl", value: glucose, attribution: Number((0.0055 * (glucose - 115)).toFixed(3)) },
    { feature: "systolic_bp_mmhg", value: sbp, attribution: Number((0.0062 * (sbp - 125)).toFixed(3)) },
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

  function handleVoiceInput() {
    const SpeechRec =
      (window as unknown as { SpeechRecognition?: new () => unknown; webkitSpeechRecognition?: new () => unknown })
        .SpeechRecognition ??
      (window as unknown as { webkitSpeechRecognition?: new () => unknown }).webkitSpeechRecognition;

    if (!SpeechRec) {
      setVoiceStatus("Web Speech API unavailable in this browser; enter vitals manually.");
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

  return (
    <div dir={t.dir} className="min-h-screen">
      {/* Mandatory Non-Medical-Device Safety Banner */}
      <div
        role="alert"
        className="border-b border-amber-300 bg-amber-50 px-4 py-2 text-center text-xs font-semibold text-amber-950 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-200"
      >
        <AlertTriangle className="mr-1.5 inline h-3.5 w-3.5" aria-hidden="true" />
        {t.disclaimer}
      </div>

      {/* Top Navigation */}
      <header className="border-b border-slate-200 bg-white/80 backdrop-blur dark:border-slate-800 dark:bg-slate-900/80">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-2">
            <Activity className="h-5 w-5 text-emerald-600" aria-hidden="true" />
            <h1 className="text-lg font-bold tracking-tight">{t.appTitle}</h1>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {offline && (
              <Badge tone="warn">
                <WifiOff className="mr-1 h-3 w-3" /> {t.offlineBanner}
              </Badge>
            )}
            {queuedCount > 0 && (
              <Button variant="secondary" onClick={handleFlushOffline} ariaLabel="Sync queued vitals">
                <RefreshCw className="h-3.5 w-3.5" /> Sync ({queuedCount})
              </Button>
            )}

            <label className="sr-only" htmlFor="locale-select">
              Language
            </label>
            <select
              id="locale-select"
              value={locale}
              onChange={(e) => setLocale(e.target.value as Locale)}
              aria-label="Select Language"
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium dark:border-slate-700 dark:bg-slate-800"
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

        {/* Role View Tabs */}
        <nav
          role="tablist"
          aria-label="Dashboard Role Views"
          className="mx-auto flex max-w-7xl gap-2 overflow-x-auto px-4 pb-3"
        >
          {(
            [
              ["patient", t.tabs.patient],
              ["doctor", t.tabs.doctor],
              ["seller", t.tabs.seller],
              ["mlops", t.tabs.mlops],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              role="tab"
              aria-selected={activeTab === key}
              onClick={() => setActiveTab(key)}
              className={`rounded-lg px-3.5 py-1.5 text-sm font-medium transition focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 ${
                activeTab === key
                  ? "bg-emerald-600 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300"
              }`}
            >
              {label}
            </button>
          ))}
        </nav>
      </header>

      <main className="mx-auto max-w-7xl space-y-6 px-4 py-6">
        {models.some((m) => m.drift === "degraded") && (
          <div
            role="alert"
            className="flex items-center justify-between rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-100"
          >
            <div className="flex items-center gap-2 font-medium">
              <AlertTriangle className="h-4 w-4 text-amber-600" />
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
        {activeTab === "patient" && (
          <div className="grid gap-6 md:grid-cols-2">
            <Card>
              <h2 className="mb-4 text-base font-semibold">{t.patient.heading}</h2>
              <div className="space-y-3">
                <div>
                  <label htmlFor="sbp-input" className="block text-xs font-medium">
                    {t.patient.sbpLabel}: <strong>{sbp}</strong>
                  </label>
                  <input
                    id="sbp-input"
                    type="range"
                    min={80}
                    max={210}
                    value={sbp}
                    onChange={(e) => setSbp(Number(e.target.value))}
                    className="w-full accent-emerald-600"
                  />
                </div>
                <div>
                  <label htmlFor="glucose-input" className="block text-xs font-medium">
                    {t.patient.glucoseLabel}: <strong>{glucose}</strong>
                  </label>
                  <input
                    id="glucose-input"
                    type="range"
                    min={60}
                    max={340}
                    value={glucose}
                    onChange={(e) => setGlucose(Number(e.target.value))}
                    className="w-full accent-emerald-600"
                  />
                </div>
                <div>
                  <label htmlFor="bmi-input" className="block text-xs font-medium">
                    {t.patient.bmiLabel}: <strong>{bmi}</strong>
                  </label>
                  <input
                    id="bmi-input"
                    type="range"
                    min={16}
                    max={45}
                    step={0.5}
                    value={bmi}
                    onChange={(e) => setBmi(Number(e.target.value))}
                    className="w-full accent-emerald-600"
                  />
                </div>
                <div className="flex flex-wrap gap-2 pt-2">
                  <Button variant="secondary" onClick={handleVoiceInput}>
                    <Mic className="h-4 w-4" /> {t.patient.voiceBtn}
                  </Button>
                  <Button variant="primary" onClick={handleQueueOffline}>
                    {t.patient.queueOfflineBtn}
                  </Button>
                </div>
                {voiceStatus && <p className="text-xs text-slate-600 dark:text-slate-400">{voiceStatus}</p>}
              </div>
            </Card>

            <Card>
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-base font-semibold">Risk &amp; {t.patient.whatIfHeading}</h2>
                <Badge tone={triageLevel === "urgent" ? "danger" : triageLevel === "see_doctor_soon" ? "warn" : "success"}>
                  Triage: {triageLevel}
                </Badge>
              </div>
              <p className="mb-3 text-sm">
                Estimated screening risk: <strong>{(baseRisk * 100).toFixed(1)}%</strong> → Counterfactual simulated risk:{" "}
                <strong className="text-emerald-600">{(whatIfRisk * 100).toFixed(1)}%</strong>
              </p>
              <div className="mb-4 space-y-2 rounded-lg bg-slate-50 p-3 dark:bg-slate-800/60">
                <label htmlFor="cf-sbp" className="block text-xs">
                  Δ Systolic BP ({deltaSbp} mmHg)
                </label>
                <input
                  id="cf-sbp"
                  type="range"
                  min={-40}
                  max={20}
                  value={deltaSbp}
                  onChange={(e) => setDeltaSbp(Number(e.target.value))}
                  className="w-full accent-emerald-600"
                />
                <label htmlFor="cf-glu" className="block text-xs">
                  Δ Glucose ({deltaGlucose} mg/dL)
                </label>
                <input
                  id="cf-glu"
                  type="range"
                  min={-90}
                  max={40}
                  value={deltaGlucose}
                  onChange={(e) => setDeltaGlucose(Number(e.target.value))}
                  className="w-full accent-emerald-600"
                />
              </div>
              <ShapForceChart items={shapItems} />
            </Card>
          </div>
        )}

        {activeTab === "doctor" && (
          <div className="grid gap-6 md:grid-cols-2">
            <Card>
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-base font-semibold">Clinician Review &amp; SHAP Drivers</h2>
                <Badge tone="warn">Conformal Check: Refer if Std &gt; 0.13</Badge>
              </div>
              <ShapForceChart items={shapItems} />
              <div className="mt-4 space-y-2 border-t border-slate-200 pt-3 dark:border-slate-800">
                <label htmlFor="override-select" className="block text-xs font-medium">
                  Override Triage Level
                </label>
                <select
                  id="override-select"
                  value={overrideTriage}
                  onChange={(e) => setOverrideTriage(e.target.value as "routine" | "see_doctor_soon" | "urgent")}
                  className="w-full rounded-lg border border-slate-300 bg-white p-2 text-sm dark:border-slate-700 dark:bg-slate-800"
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
                  className="w-full rounded-lg border border-slate-300 bg-white p-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                />
                <Button
                  onClick={() => {
                    setAuditLogs((prev) => [`doctor override -> ${overrideTriage}: ${overrideNotes || "logged"}`, ...prev]);
                    setOverrideNotes("");
                  }}
                >
                  Record Override &amp; Feedback
                </Button>
              </div>
            </Card>

            <Card>
              <h2 className="mb-3 text-base font-semibold">Clinical Audit Log &amp; FHIR R4 Bundle</h2>
              <ul className="mb-4 space-y-1.5 text-xs">
                {auditLogs.map((entry, idx) => (
                  <li key={idx} className="rounded bg-slate-100 px-2.5 py-1.5 dark:bg-slate-800">
                    {entry}
                  </li>
                ))}
              </ul>
              <pre className="overflow-x-auto rounded-lg bg-slate-950 p-3 text-xs text-emerald-300">
                {JSON.stringify(
                  {
                    resourceType: "Bundle",
                    type: "collection",
                    entry: [
                      { resourceType: "Patient", id: "PAT-DEMO-01" },
                      { resourceType: "Observation", code: "8480-6", value: sbp, unit: "mmHg" },
                      { resourceType: "RiskAssessment", probability: baseRisk, triage: triageLevel },
                    ],
                  },
                  null,
                  2
                )}
              </pre>
            </Card>
          </div>
        )}

        {activeTab === "seller" && (
          <div className="grid gap-6 md:grid-cols-2">
            <Card>
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-base font-semibold">
                  <TrendingUp className="mr-1 inline h-4 w-4 text-emerald-600" />
                  Elasticity Curve &amp; MRP Guardrails
                </h2>
                <Badge tone="success">MRP Cap: ₹{mrpCap}</Badge>
              </div>
              <ElasticityChart points={elasticityPoints} />
              <div className="mt-4 space-y-2">
                <label htmlFor="seller-price" className="block text-xs font-medium">
                  Active Anchor Price: ₹{currentPrice}
                </label>
                <input
                  id="seller-price"
                  type="range"
                  min={650}
                  max={1400}
                  value={currentPrice}
                  onChange={(e) => setCurrentPrice(Number(e.target.value))}
                  className="w-full accent-emerald-600"
                />
              </div>
            </Card>

            <Card>
              <h2 className="mb-3 text-base font-semibold">Policy Replay &amp; Approval Queue</h2>
              <div className="mb-4 space-y-2 rounded-lg bg-slate-50 p-3 text-xs dark:bg-slate-800/70">
                <label htmlFor="replay-scrubber" className="block font-medium">
                  Policy Replay Step: Day {POLICY_REPLAY[replayDayIdx].day}
                </label>
                <input
                  id="replay-scrubber"
                  type="range"
                  min={0}
                  max={POLICY_REPLAY.length - 1}
                  value={replayDayIdx}
                  onChange={(e) => setReplayDayIdx(Number(e.target.value))}
                  className="w-full accent-emerald-600"
                />
                <p>
                  Price: <strong>₹{POLICY_REPLAY[replayDayIdx].price}</strong> | Competitor: ₹
                  {POLICY_REPLAY[replayDayIdx].competitorPrice} | Units: {POLICY_REPLAY[replayDayIdx].unitsSold} | Profit:{" "}
                  <strong>₹{POLICY_REPLAY[replayDayIdx].profit}</strong>
                </p>
              </div>
              <div className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-700">
                <div>
                  <p className="font-semibold">SKU-DIWALI-1 (+12.5% move)</p>
                  <p className="text-slate-500">Status: {approvalStatus}</p>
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
            </Card>
          </div>
        )}

        {activeTab === "mlops" && (
          <Card>
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-base font-semibold">
                <ShieldCheck className="mr-1 inline h-4 w-4 text-emerald-600" />
                MLOps Registry, Drift Status &amp; One-Click Rollback
              </h2>
              <div className="flex items-center gap-2">
                <Button
                  variant="secondary"
                  onClick={() =>
                    setModels((prev) =>
                      prev.map((item, idx) =>
                        idx === 0
                          ? { ...item, drift: item.drift === "healthy" ? "degraded" : "healthy" }
                          : item
                      )
                    )
                  }
                >
                  Toggle Drift Simulation
                </Button>
                <Badge tone={models.some((m) => m.drift === "degraded") ? "warn" : "success"}>
                  <CheckCircle2 className="mr-1 h-3 w-3" />{" "}
                  {models.some((m) => m.drift === "degraded")
                    ? "Drift Degraded Banner Active"
                    : "All Services Healthy"}
                </Badge>
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800">
                    <th className="py-2">Registered Model</th>
                    <th className="py-2">@champion</th>
                    <th className="py-2">Previous</th>
                    <th className="py-2">Drift Status</th>
                    <th className="py-2">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {models.map((m) => (
                    <tr key={m.name} className="border-b border-slate-100 dark:border-slate-800/60">
                      <td className="py-2 font-mono text-xs">{m.name}</td>
                      <td className="py-2 font-semibold">{m.champion}</td>
                      <td className="py-2 text-slate-500">{m.previous}</td>
                      <td className="py-2">
                        <Badge tone={m.drift === "degraded" ? "warn" : "success"}>{m.drift}</Badge>
                      </td>
                      <td className="py-2">
                        <Button variant="secondary" onClick={() => handleRollback(m.name)}>
                          Rollback to {m.previous}
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        )}
      </main>
    </div>
  );
}
