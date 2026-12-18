"use client";

import React from "react";
import Link from "next/link";
import { Activity, AlertTriangle, Compass, FlaskConical, TrendingUp } from "lucide-react";
import { useGuide } from "@/components/guide/GuideContext";

export function SkyCollageHero() {
  const { setShowOnboarding } = useGuide();

  return (
    <section
      data-tour="tour-hero"
      className="craft-hero-sky relative overflow-hidden pt-5"
    >
      {/* Decorative soft paper clouds & sunlit hillside SVG collage matching Craft hero */}
      <svg
        aria-hidden="true"
        viewBox="0 0 1440 520"
        preserveAspectRatio="none"
        className="pointer-events-none absolute inset-x-0 bottom-0 h-80 w-full sm:h-96"
      >
        {/* Soft puffy paper clouds */}
        <ellipse cx="140" cy="110" rx="150" ry="62" fill="#FFFFFF" fillOpacity="0.65" />
        <ellipse cx="260" cy="130" rx="110" ry="48" fill="#FFFFFF" fillOpacity="0.55" />
        <ellipse cx="1290" cy="95" rx="170" ry="68" fill="#FFFFFF" fillOpacity="0.65" />
        <ellipse cx="1160" cy="120" rx="110" ry="44" fill="#FFFFFF" fillOpacity="0.55" />

        {/* Distant cloud skyline ribbon */}
        <path
          d="M0,330 Q180,250 380,310 T760,295 T1140,275 T1440,320 L1440,520 L0,520 Z"
          fill="#EBF2FA"
        />
        {/* Left soft sage-slate cutout */}
        <path d="M-20,370 C140,320 280,395 440,420 L440,520 L-20,520 Z" fill="#D9ECE1" />
        {/* Right butter-yellow paper hill cutout */}
        <path
          d="M990,390 C1120,315 1290,305 1460,340 L1460,520 L990,520 Z"
          fill="#FCE07A"
        />
        {/* Subtle textured hatch strokes on yellow hill */}
        <path
          d="M1110,415 q30,-20 65,0 M1175,445 q30,-20 65,0 M1255,405 q30,-20 65,0"
          stroke="#E5B940"
          strokeWidth="2.5"
          strokeLinecap="round"
          fill="none"
        />
      </svg>

      {/* Hero Typography & Single Primary Pill */}
      <div className="relative z-10 mx-auto max-w-3xl px-4 pb-10 pt-10 text-center sm:pt-14">
        <div className="mb-4 inline-flex items-center gap-1.5 rounded-full border border-black/10 bg-white/80 px-3 py-1 text-[11px] font-semibold text-[#111315] backdrop-blur">
          <AlertTriangle className="h-3 w-3 text-[#C87A00]" aria-hidden="true" />
          <span>Educational Research Prototype — Not a Medical Device</span>
        </div>

        <h1 className="text-4xl font-extrabold tracking-tight text-[#111315] sm:text-5xl md:text-[56px] md:leading-[1.06]">
          Your calm workspace for healthcare AI and smart pricing
        </h1>

        <p className="mx-auto mt-4 max-w-xl text-sm leading-relaxed text-[#3D434D] sm:text-base">
          Clinical screening with SHAP &amp; conformal doctor deferral paired with MRP-guarded RL
          dynamic pricing and diagnostic lab load balancing.
        </p>

        <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
          <Link
            href="/workspace"
            className="rounded-full bg-[#111315] px-6 py-3 text-sm font-semibold text-white shadow-[0_8px_20px_rgba(17,19,21,0.18)] transition hover:bg-[#272A30]"
          >
            Launch Interactive Workspace
          </Link>
          <button
            type="button"
            onClick={() => setShowOnboarding(true)}
            className="inline-flex items-center gap-1.5 rounded-full border border-black/10 bg-white/95 px-5 py-3 text-sm font-semibold text-[#111315] backdrop-blur transition hover:bg-white"
          >
            <Compass className="h-4 w-4 text-[#2756D9]" aria-hidden="true" />
            <span>Start Guided Tour</span>
          </button>
          <a
            href="#architecture"
            className="rounded-full border border-black/10 bg-white/85 px-5 py-3 text-sm font-semibold text-[#111315] backdrop-blur transition hover:bg-white"
          >
            View Architecture
          </a>
        </div>
      </div>

      {/* Centered Rising White App Window Mockup (Signature Craft Hero Focal Piece) */}
      <div className="relative z-10 mx-auto max-w-4xl px-4">
        <div className="overflow-hidden rounded-t-[26px] border border-b-0 border-black/10 bg-white shadow-[0_-12px_50px_rgba(17,19,21,0.12)]">
          {/* App Window Title Bar */}
          <div className="flex items-center justify-between border-b border-black/[0.06] bg-[#FAFAFB] px-5 py-3">
            <div className="flex items-center gap-2">
              <span className="h-2.5 w-2.5 rounded-full bg-[#FF605C]" />
              <span className="h-2.5 w-2.5 rounded-full bg-[#FFBD44]" />
              <span className="h-2.5 w-2.5 rounded-full bg-[#00CA4E]" />
              <span className="ml-3 text-xs font-semibold text-[#5C626E]">
                VitalMind Workbench · Live FastAPI + ONNX INT8
              </span>
            </div>
            <span className="rounded-full bg-[#EEF2FF] px-2.5 py-0.5 font-mono text-[10px] font-semibold text-[#2756D9]">
              82 Python + 9 JS tests passing
            </span>
          </div>

          {/* Nested App Window Interior */}
          <div className="grid gap-4 p-5 sm:grid-cols-12">
            {/* Soft Left Sidebar */}
            <aside className="hidden space-y-1.5 rounded-2xl bg-[#F7F8FA] p-3 text-left text-xs sm:col-span-3 sm:block">
              <p className="px-2 pb-1 text-[10px] font-bold uppercase tracking-wider text-[#8C929D]">
                Workspaces
              </p>
              <div className="rounded-xl bg-white px-2.5 py-1.5 font-semibold text-[#111315] shadow-sm">
                Patient Screening
              </div>
              <div className="rounded-xl px-2.5 py-1.5 text-[#5C626E]">Clinician Queue</div>
              <div className="rounded-xl px-2.5 py-1.5 text-[#5C626E]">PriceMind RL</div>
              <div className="rounded-xl px-2.5 py-1.5 text-[#5C626E]">Lab Bridge (MedX)</div>
              <div className="rounded-xl px-2.5 py-1.5 text-[#5C626E]">MLOps &amp; Drift</div>
            </aside>

            {/* Three Pastel Document Mini Cards */}
            <div className="grid gap-3 sm:col-span-9 sm:grid-cols-3">
              <Link
                href="/workspace?tab=patient"
                className="group rounded-2xl border border-[#F6CCD6] bg-[#FFF2F5] p-4 text-left transition hover:-translate-y-0.5"
              >
                <div className="mb-2 flex items-center justify-between">
                  <Activity className="h-4 w-4 text-[#C83737]" />
                  <span className="rounded-full bg-white px-2 py-0.5 font-mono text-[10px] font-semibold text-[#C83737]">
                    ONNX INT8
                  </span>
                </div>
                <p className="text-sm font-bold text-[#111315]">VitalSense Screening</p>
                <p className="mt-1 text-xs text-[#5C626E]">
                  Conformal deferral, SHAP drivers &amp; WHO lifestyle plans.
                </p>
              </Link>

              <Link
                href="/workspace?tab=seller"
                className="group rounded-2xl border border-[#F5DF87] bg-[#FFF8DB] p-4 text-left transition hover:-translate-y-0.5"
              >
                <div className="mb-2 flex items-center justify-between">
                  <TrendingUp className="h-4 w-4 text-[#A16207]" />
                  <span className="rounded-full bg-white px-2 py-0.5 font-mono text-[10px] font-semibold text-[#854D0E]">
                    MRP Capped
                  </span>
                </div>
                <p className="text-sm font-bold text-[#111315]">PriceMind RL Engine</p>
                <p className="mt-1 text-xs text-[#5C626E]">
                  LightGBM quantiles, SAC/CQL policy &amp; Fairlearn proxy checks.
                </p>
              </Link>

              <Link
                href="/workspace?tab=lab"
                className="group rounded-2xl border border-[#B2E3C5] bg-[#E8F9EF] p-4 text-left transition hover:-translate-y-0.5"
              >
                <div className="mb-2 flex items-center justify-between">
                  <FlaskConical className="h-4 w-4 text-[#15803D]" />
                  <span className="rounded-full bg-white px-2 py-0.5 font-mono text-[10px] font-semibold text-[#15803D]">
                    Patient-Blind
                  </span>
                </div>
                <p className="text-sm font-bold text-[#111315]">Diagnostic Lab Bridge</p>
                <p className="mt-1 text-xs text-[#5C626E]">
                  Off-peak &amp; reagent-expiry discounts with zero clinical bias.
                </p>
              </Link>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
