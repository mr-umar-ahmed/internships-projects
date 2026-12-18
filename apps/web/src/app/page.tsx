"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  Activity,
  ArrowRight,
  Check,
  Database,
  FileCode2,
  FlaskConical,
  HeartPulse,
  Lock,
  ShieldCheck,
  Sparkles,
  Stethoscope,
  TrendingUp,
} from "lucide-react";

import { SkyCollageHero } from "@/components/CraftArtwork";
import { FloatingCraftNav } from "@/components/Navbar";
import { useGuide } from "@/components/guide/GuideContext";
import { WhatIsThisBanner } from "@/components/guide/WhatIsThisBanner";
import { JargonTooltip } from "@/components/guide/JargonTooltip";
import { formatMetricInWords } from "@/lib/guideCopy";

interface ModelShowcaseCard {
  id: string;
  title: string;
  tag: string;
  metric: string;
  detail: string;
  frameBg: string;
  frameText: string;
}

const MODEL_CARDS: ModelShowcaseCard[] = [
  {
    id: "pima-xgb",
    title: "PIMA XGBoost",
    tag: "Tabular Baseline",
    metric: "AUROC 0.8192 · ECE 0.0446",
    detail: "Stratified & patient-split clinical baseline with isotonic calibration.",
    frameBg: "bg-[#E86C3A]",
    frameText: "text-white",
  },
  {
    id: "fl-dp",
    title: "Flower FL + Opacus",
    tag: "Privacy-Preserving",
    metric: "AUROC 0.8622 · ε = 8.303",
    detail: "4 non-IID simulated Indian hospitals trained with cumulative Rényi DP.",
    frameBg: "bg-[#F6DCE3]",
    frameText: "text-[#111315]",
  },
  {
    id: "sac-rl",
    title: "Constrained SAC",
    tag: "Dynamic Pricing",
    metric: "₹298,284 profit · 0.0% viol.",
    detail: "Stable-Baselines3 SAC projected strictly inside Legal MRP & margin bounds.",
    frameBg: "bg-[#E6524B]",
    frameText: "text-white",
  },
  {
    id: "onnx-cpu",
    title: "ONNX INT8 Engine",
    tag: "FastAPI Serving",
    metric: "0.085 ms p95 · 4.73 KB",
    detail: "Quantized CPU inference paired with Prometheus histograms & OTel spans.",
    frameBg: "bg-[#96C4E8]",
    frameText: "text-[#111315]",
  },
  {
    id: "lab-bridge",
    title: "Lab Slot Bridge",
    tag: "MedX Integration",
    metric: "Var -52.8% · Mean ₹1,108",
    detail: "Off-peak & reagent-expiry markdowns completely blind to patient diagnosis.",
    frameBg: "bg-[#1C1E22]",
    frameText: "text-white",
  },
];

const MODEL_PLAIN_MEANING: Record<string, { verdict: string; termId: string }> = {
  "pima-xgb": {
    verdict: `${formatMetricInWords("auroc", 0.8192)}. ${formatMetricInWords("ece", 0.0446)}.`,
    termId: "auroc",
  },
  "fl-dp": {
    verdict: `${formatMetricInWords("auroc", 0.8622)}. ${formatMetricInWords("epsilon", 8.303)}.`,
    termId: "epsilon",
  },
  "sac-rl": {
    verdict: `Simulated ₹298,284 revenue balance over 30 days. ${formatMetricInWords("viol", 0)}.`,
    termId: "rl_cql",
  },
  "onnx-cpu": {
    verdict: formatMetricInWords("p95", 0.085),
    termId: "onnx",
  },
  "lab-bridge": {
    verdict: `${formatMetricInWords("var_drop", 52.8)} without ever reading diagnosis history.`,
    termId: "reagent_expiry",
  },
};

export default function CraftEditorialHomePage() {
  const { viewMode } = useGuide();
  const [selectedCard, setSelectedCard] = useState<ModelShowcaseCard>(MODEL_CARDS[0]);
  const selectedPlain = MODEL_PLAIN_MEANING[selectedCard.id] ?? MODEL_PLAIN_MEANING["pima-xgb"];

  return (
    <div className="min-h-screen bg-white text-[#111315]">
      <FloatingCraftNav activeRoute="home" />
      <SkyCollageHero />

      <div className="mx-auto max-w-5xl px-4 pt-8">
        <WhatIsThisBanner tab="home" />
      </div>

      {/* Section 2: Clean Category Strip & Colorful Persona Tiles */}
      <section className="mx-auto max-w-5xl px-4 py-16 text-center">
        <h2 className="text-2xl font-bold tracking-tight sm:text-3xl">
          One platform for responsible ML workflows
        </h2>

        <div className="mt-8 grid grid-cols-2 gap-4 sm:grid-cols-5">
          {[
            { icon: HeartPulse, label: "Screening" },
            { icon: Sparkles, label: "Explainable AI" },
            { icon: TrendingUp, label: "RL Pricing" },
            { icon: FlaskConical, label: "Lab Bridge" },
            { icon: ShieldCheck, label: "Drift Guard" },
          ].map(({ icon: Icon, label }) => (
            <div
              key={label}
              className="flex flex-col items-center gap-2 rounded-2xl border border-black/[0.06] bg-[#FAFAFB] px-3 py-4 text-xs font-semibold text-[#3D434D]"
            >
              <Icon className="h-5 w-5 text-[#111315]" aria-hidden="true" />
              <span>{label}</span>
            </div>
          ))}
        </div>

        <h3 className="mt-16 text-xl font-bold tracking-tight sm:text-2xl">
          Built around real user roles
        </h3>
        <div data-tour="tour-personas" className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-5">
          {[
            {
              role: "Patient",
              bg: "bg-[#F6D5BA]",
              sub: "Vitals & multilingual PWA",
              tab: "patient",
              icon: HeartPulse,
            },
            {
              role: "Clinician",
              bg: "bg-[#BCE4C8]",
              sub: "Conformal deferral & FHIR",
              tab: "doctor",
              icon: Stethoscope,
            },
            {
              role: "Seller",
              bg: "bg-[#FAE18D]",
              sub: "Elasticity & MRP caps",
              tab: "seller",
              icon: TrendingUp,
            },
            {
              role: "Lab Ops",
              bg: "bg-[#BDD4FA]",
              sub: "MedX slot load balancer",
              tab: "lab",
              icon: FlaskConical,
            },
            {
              role: "MLOps",
              bg: "bg-[#DCD1F8]",
              sub: "Evidently drift & rollback",
              tab: "mlops",
              icon: Activity,
            },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <Link
                key={item.role}
                href={`/workspace?tab=${item.tab}`}
                className="group text-left"
              >
                <div
                  className={`${item.bg} flex aspect-square items-center justify-center rounded-2xl transition duration-200 group-hover:-translate-y-1`}
                >
                  <Icon className="h-10 w-10 text-[#111315]" aria-hidden="true" />
                </div>
                <p className="mt-2.5 text-sm font-bold text-[#111315]">{item.role}</p>
                <p className="text-xs text-[#5C626E]">{item.sub}</p>
              </Link>
            );
          })}
        </div>
      </section>

      {/* Section 3: Periwinkle Blue Feature Showcase Block (VitalSense XAI) */}
      <section id="vitalsense" className="mx-auto max-w-5xl px-4 py-6">
        <div className="grid items-center gap-8 rounded-[32px] bg-[#BDCEF9] p-7 sm:p-12 md:grid-cols-12">
          {/* Layered Floating Paper Cards on Left */}
          <div className="relative flex flex-col items-center justify-center gap-4 md:col-span-6">
            <div className="craft-paper-tilt-left w-full max-w-sm rounded-2xl border border-black/5 bg-[#FFF6EB] p-5 shadow-md">
              <p className="text-xs font-semibold text-[#8C6239]">Counterfactual Simulation</p>
              <p className="mt-1 text-sm font-bold text-[#111315]">
                Lower Glucose 168 → 133 mg/dL &amp; SBP -15 mmHg
              </p>
              <div className="mt-3 flex items-center justify-between rounded-xl bg-white px-3 py-2 text-xs font-mono">
                <span>Estimated Risk Reduction</span>
                <span className="font-bold text-[#15803D]">-18.4%</span>
              </div>
            </div>

            <div className="craft-paper-tilt-right -mt-6 w-full max-w-sm rounded-2xl border border-black/5 bg-white p-5 shadow-xl">
              <div className="flex items-center justify-between">
                <span className="text-sm font-bold text-[#111315]">VitalSense Screening</span>
                <span className="rounded-full bg-[#FEF3C7] px-2.5 py-0.5 text-[10px] font-bold text-[#78350F]">
                  Refer if Std &gt; 0.13
                </span>
              </div>
              <div className="mt-3 space-y-2 text-xs">
                <div>
                  <div className="mb-1 flex justify-between font-mono text-[11px]">
                    <span>glucose_mg_dl (168)</span>
                    <span className="text-[#C83737]">+0.291</span>
                  </div>
                  <div className="h-2 rounded-full bg-[#ECEEF2]">
                    <div className="h-full w-4/5 rounded-full bg-[#E6524B]" />
                  </div>
                </div>
                <div>
                  <div className="mb-1 flex justify-between font-mono text-[11px]">
                    <span>systolic_bp_mmhg (146)</span>
                    <span className="text-[#C83737]">+0.130</span>
                  </div>
                  <div className="h-2 rounded-full bg-[#ECEEF2]">
                    <div className="h-full w-2/5 rounded-full bg-[#E6524B]" />
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Right Editorial Explanation */}
          <div className="md:col-span-6">
            <h2 className="text-2xl font-bold tracking-tight text-[#111315] sm:text-3xl">
              Understand every risk score before acting
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-[#252B37]">
              VitalSense never acts as a black box. When predictive uncertainty rises, conformal
              sets automatically defer borderline cases to human clinicians alongside faithful SHAP
              and actionable DiCE counterfactuals.
            </p>
            <ul className="mt-5 grid grid-cols-1 gap-2.5 text-xs font-semibold text-[#111315] sm:grid-cols-2">
              {[
                "Conformal doctor deferral",
                "Fairlearn Equalized Odds check",
                "WHO & ICMR-NIN habits",
                "DPDP 2023 consent & erasure",
              ].map((feat) => (
                <li key={feat} className="flex items-center gap-2">
                  <span className="flex h-4 w-4 items-center justify-center rounded-full bg-white text-[#111315]">
                    <Check className="h-3 w-3" />
                  </span>
                  {feat}
                </li>
              ))}
            </ul>
            <Link
              href="/workspace?tab=patient"
              className="mt-6 inline-flex items-center gap-2 rounded-full bg-white px-5 py-2.5 text-xs font-bold text-[#111315] shadow-sm transition hover:bg-[#F5F6F8]"
            >
              Try VitalSense Screening <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </section>

      {/* Section 4: Warm Butter Yellow Showcase Block (PriceMind RL) */}
      <section id="pricemind" className="mx-auto max-w-5xl px-4 py-6">
        <div className="grid items-center gap-8 rounded-[32px] bg-[#FCE786] p-7 sm:p-12 md:grid-cols-12">
          <div className="md:col-span-5">
            <h2 className="text-2xl font-bold tracking-tight text-[#111315] sm:text-3xl">
              Price dynamically without crossing ethical lines
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-[#3B3318]">
              Train bandits and offline CQL/IQL agents inside an M5 &amp; Olist calibrated market
              simulator. Verify policy value with Doubly Robust OPE confidence intervals while
              clamping every quote under Indian MRP caps.
            </p>
            <Link
              href="/workspace?tab=seller"
              className="mt-6 inline-flex items-center gap-2 rounded-full bg-white px-5 py-2.5 text-xs font-bold text-[#111315] shadow-sm transition hover:bg-[#F5F6F8]"
            >
              Open Seller Workbench <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          {/* 2x2 Crisp White Widget Grid inside Butter Canvas */}
          <div className="grid gap-3.5 sm:col-span-7 sm:grid-cols-2 md:col-span-7">
            {[
              {
                title: "LightGBM Quantile Demand",
                badge: "p10 / p50 / p90",
                body: "Live quote API optimizes expected margin over demand intervals.",
              },
              {
                title: "Indian Legal MRP Caps",
                badge: "0.0% Violations",
                body: "Deterministic PriceGuardrailEngine blocks below-cost & over-MRP quotes.",
              },
              {
                title: "Zero Pincode Bias",
                badge: "Fairlearn Audited",
                body: "Schema contract rejects pincode, caste, gender & demographic proxies.",
              },
              {
                title: "CUPED + Shadow Mode",
                badge: "Approval > 10%",
                body: "Runs shadow RL beside production rules with human escalation queue.",
              },
            ].map((widget) => (
              <div
                key={widget.title}
                className="rounded-2xl border border-black/[0.06] bg-white p-4 shadow-sm"
              >
                <span className="inline-block rounded-full bg-[#FEF3C7] px-2.5 py-0.5 font-mono text-[10px] font-bold text-[#854D0E]">
                  {widget.badge}
                </span>
                <h3 className="mt-2 text-sm font-bold text-[#111315]">{widget.title}</h3>
                <p className="mt-1 text-xs leading-relaxed text-[#5C626E]">{widget.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Section 5: 3-Column Pastel Pillar Cards (Sky / Lavender / Mint) */}
      <section id="lab-bridge" className="mx-auto max-w-5xl px-4 py-12">
        <div className="text-center">
          <h2 className="text-2xl font-bold tracking-tight sm:text-3xl">
            Built for offline clinics, doctors, and diagnostic labs
          </h2>
          <p className="mx-auto mt-2 max-w-xl text-sm text-[#5C626E]">
            Every layer connects cleanly from edge PWA capture to clinical review and MedX lab
            scheduling.
          </p>
        </div>

        <div className="mt-8 grid gap-5 md:grid-cols-3">
          <div className="rounded-[26px] bg-[#D6E6FF] p-5">
            <h3 className="text-base font-bold">Offline PWA + Voice</h3>
            <p className="mt-1 text-xs text-[#25324B]">
              IndexedDB vitals queuing in EN, HI, KN &amp; UR (RTL) for weak connectivity.
            </p>
            <div className="mt-4 rounded-2xl bg-white p-3.5 text-xs shadow-sm">
              <p className="font-semibold text-[#111315]">Queued Offline Sync</p>
              <p className="mt-1 font-mono text-[11px] text-[#5C626E]">
                sw.js · Background Sync Ready
              </p>
            </div>
          </div>

          <div className="rounded-[26px] bg-[#E3DAFF] p-5">
            <h3 className="text-base font-bold">Doctor Audit &amp; FHIR Mock</h3>
            <p className="mt-1 text-xs text-[#2B2344]">
              Clinician overrides scrub Aadhaar/phone PII automatically before PostgreSQL storage.
            </p>
            <div className="mt-4 rounded-2xl bg-white p-3.5 text-xs shadow-sm">
              <p className="font-semibold text-[#111315]">FHIR R4 Bundle Envelope</p>
              <p className="mt-1 font-mono text-[11px] text-[#5C626E]">
                is_mock_only=True · ABDM Schema
              </p>
            </div>
          </div>

          <div className="rounded-[26px] bg-[#C4F0D4] p-5">
            <h3 className="text-base font-bold">MedX Lab Slot Bridge</h3>
            <p className="mt-1 text-xs text-[#143B23]">
              Smoothes morning bottlenecks &amp; expiring reagent waste with 0 clinical leakage.
            </p>
            <div className="mt-4 rounded-2xl bg-white p-3.5 text-xs shadow-sm">
              <p className="font-semibold text-[#111315]">Afternoon Utilization &lt; 45%</p>
              <p className="mt-1 font-mono text-[11px] text-[#15803D]">
                -15% Off-Peak · +HTTP 422 Health Ban
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Section 6: Colorful Model Card / Benchmark Gallery Strip */}
      <section id="models" data-tour="tour-models-section" className="mx-auto max-w-5xl px-4 py-12">
        <div className="text-center">
          <h2 className="text-2xl font-bold tracking-tight sm:text-3xl">
            Verified benchmarks, zero fabricated claims
          </h2>
          <p className="mt-2 text-sm text-[#5C626E]">
            Click any card to inspect script-verified outputs generated via{" "}
            <code className="rounded bg-[#F3F4F6] px-1.5 py-0.5 font-mono text-xs">
              make benchmarks
            </code>
            .
          </p>
        </div>

        <div className="mt-8 grid gap-4 sm:grid-cols-5">
          {MODEL_CARDS.map((card) => {
            const active = selectedCard.id === card.id;
            return (
              <button
                key={card.id}
                type="button"
                onClick={() => setSelectedCard(card)}
                className={`rounded-2xl p-2 text-left transition ${card.frameBg} ${card.frameText} ${
                  active ? "ring-4 ring-[#111315]/20 -translate-y-1" : "hover:-translate-y-0.5"
                }`}
              >
                <div className="flex h-36 flex-col justify-between rounded-xl bg-white/95 p-3 text-[#111315]">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-[#5C626E]">
                    {card.tag}
                  </span>
                  <div>
                    <p className="text-xs font-extrabold">{card.title}</p>
                    <p className="mt-1 font-mono text-[10px] font-semibold text-[#2756D9]">
                      {card.metric}
                    </p>
                  </div>
                </div>
              </button>
            );
          })}
        </div>

        <div className="mt-5 rounded-2xl border border-black/[0.08] bg-[#F8F9FB] p-5 text-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <span className="font-mono text-xs font-bold text-[#2756D9]">
                {selectedCard.tag}
              </span>
              <h3 className="text-base font-bold text-[#111315]">{selectedCard.title}</h3>
            </div>
            <span className="rounded-full bg-white px-3 py-1 font-mono text-xs font-bold text-[#111315] shadow-sm">
              {selectedCard.metric}
            </span>
          </div>
          <p className="mt-2 text-xs text-[#5C626E]">{selectedCard.detail}</p>
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-black/10 pt-3 text-xs">
            <p className="text-[#111315]">
              <strong className="font-semibold">In plain English: </strong>
              {selectedPlain.verdict}
            </p>
            <div className="flex items-center gap-2">
              <JargonTooltip termId={selectedPlain.termId} />
              {viewMode === "technical" && (
                <span className="rounded-full bg-white px-2.5 py-0.5 font-mono text-[10px] text-[#5C626E] ring-1 ring-black/10">
                  Raw: {selectedCard.metric}
                </span>
              )}
            </div>
          </div>
        </div>
      </section>

      {/* Section 7: 4-Tile Core Stack */}
      <section id="architecture" className="mx-auto max-w-5xl px-4 py-10 text-center">
        <h2 className="text-2xl font-bold tracking-tight sm:text-3xl">Engineered cleanly end to end</h2>
        <div className="mt-7 grid grid-cols-2 gap-4 sm:grid-cols-4">
          <div className="rounded-2xl bg-[#FF5B24] p-5 text-left text-white shadow-sm">
            <FileCode2 className="h-6 w-6" />
            <p className="mt-3 text-sm font-bold">FastAPI + ONNX</p>
            <p className="mt-1 text-xs text-white/90">RBAC JWT, OpenTelemetry &amp; /metrics</p>
          </div>
          <div className="rounded-2xl border border-black/10 bg-white p-5 text-left shadow-sm">
            <Lock className="h-6 w-6 text-[#111315]" />
            <p className="mt-3 text-sm font-bold">Flower + Opacus</p>
            <p className="mt-1 text-xs text-[#5C626E]">Non-IID hospital FL + Rényi DP</p>
          </div>
          <div className="rounded-2xl bg-[#111315] p-5 text-left text-white shadow-sm">
            <Database className="h-6 w-6 text-white" />
            <p className="mt-3 text-sm font-bold">Postgres + DuckDB</p>
            <p className="mt-1 text-xs text-white/75">Alembic migrations &amp; Redis TTL</p>
          </div>
          <div className="rounded-2xl border border-black/10 bg-white p-5 text-left shadow-sm">
            <ShieldCheck className="h-6 w-6 text-[#15803D]" />
            <p className="mt-3 text-sm font-bold">Evidently + Chaos</p>
            <p className="mt-1 text-xs text-[#5C626E]">Drift degraded banner &amp; 503 probes</p>
          </div>
        </div>
      </section>

      {/* Section 8: Contrasting Deployment Tiers (White Card vs Solid Black Card) */}
      <section className="mx-auto max-w-4xl px-4 py-12">
        <h2 className="text-center text-2xl font-bold tracking-tight sm:text-3xl">
          Run free in browser or full local stack
        </h2>
        <div className="mt-8 grid gap-6 sm:grid-cols-2">
          <div className="flex flex-col justify-between rounded-[28px] border border-black/10 bg-white p-7 shadow-sm">
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-[#5C626E]">
                Cloud Preview (Vercel)
              </p>
              <p className="mt-2 text-2xl font-extrabold text-[#111315]">₹0 · Zero Setup</p>
              <p className="mt-2 text-xs text-[#5C626E]">
                Inspect all 5 workspaces interactively in the browser with client fallback or point
                to your running local FastAPI server.
              </p>
            </div>
            <Link
              href="/workspace"
              className="mt-6 inline-flex w-full items-center justify-center rounded-full bg-[#111315] px-5 py-2.5 text-xs font-bold text-white transition hover:bg-[#2A2D34]"
            >
              Open Live Workspace
            </Link>
          </div>

          <div className="flex flex-col justify-between rounded-[28px] bg-[#101216] p-7 text-white shadow-lg">
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-[#9CE2B5]">
                Full Local Stack (Docker + uv)
              </p>
              <p className="mt-2 text-2xl font-extrabold">make demo · &lt; 10 min</p>
              <p className="mt-2 text-xs text-white/75">
                Runs real ONNX INT8 &amp; LightGBM serving, PostgreSQL + Redis, Prometheus &amp;
                Grafana dashboards, and 81+ automated tests locally on CPU.
              </p>
            </div>
            <a
              href="https://github.com/mr-umar-ahmed/internships-projects"
              target="_blank"
              rel="noreferrer"
              className="mt-6 inline-flex w-full items-center justify-center rounded-full bg-white px-5 py-2.5 text-xs font-bold text-[#111315] transition hover:bg-[#ECEEF2]"
            >
              View GitHub Monorepo
            </a>
          </div>
        </div>
      </section>

      {/* Section 9: Soft Mint Final CTA Block */}
      <section className="mx-auto max-w-5xl px-4 pb-16 pt-4">
        <div className="relative overflow-hidden rounded-[32px] bg-[#9CE2B5] px-6 py-14 text-center">
          <svg
            aria-hidden="true"
            viewBox="0 0 1200 220"
            preserveAspectRatio="none"
            className="pointer-events-none absolute inset-0 h-full w-full opacity-35"
          >
            <path
              d="M0,170 Q300,60 600,150 T1200,120"
              fill="none"
              stroke="#FFFFFF"
              strokeWidth="42"
            />
          </svg>
          <div className="relative z-10">
            <h2 className="text-3xl font-extrabold tracking-tight text-[#111315]">
              Ready to explore?
            </h2>
            <p className="mx-auto mt-2 max-w-md text-sm font-medium text-[#163B24]">
              Test clinical screening, dynamic pricing guardrails, and live MLOps drift controls in
              one calm workspace.
            </p>
            <div className="mt-6 flex flex-wrap justify-center gap-3">
              <Link
                href="/workspace"
                className="rounded-full bg-[#111315] px-6 py-3 text-sm font-bold text-white transition hover:bg-[#272A30]"
              >
                Open Workspace
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Solid Black Editorial Footer */}
      <footer className="bg-[#0A0B0D] px-6 py-12 text-xs text-white/75">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-6">
          <div>
            <p className="text-sm font-bold text-white">VitalMind · internships-projects</p>
            <p className="mt-1 text-white/60">
              NOT A MEDICAL DEVICE. Public &amp; synthetic educational datasets only.
            </p>
          </div>
          <div className="flex flex-wrap gap-5 font-medium">
            <Link href="/workspace?tab=patient" className="hover:text-white">
              Patient UI
            </Link>
            <Link href="/workspace?tab=doctor" className="hover:text-white">
              Clinician Queue
            </Link>
            <Link href="/workspace?tab=seller" className="hover:text-white">
              PriceMind RL
            </Link>
            <Link href="/workspace?tab=mlops" className="hover:text-white">
              MLOps Drift
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
