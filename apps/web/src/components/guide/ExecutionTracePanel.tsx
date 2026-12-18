"use client";

import React, { useState } from "react";
import { Activity, CheckCircle2, ChevronDown, ChevronRight, ShieldAlert } from "lucide-react";
import { useGuide } from "@/components/guide/GuideContext";
import { TRANSLATIONS } from "@/lib/i18n";

export interface TraceStep {
  id: string;
  stage: "Input" | "Validation" | "Model" | "Safety Check" | "Explanation" | "Output";
  summary: string;
  timingMs: number;
  status: "ok" | "warning" | "blocked";
  details: string;
}

export function ExecutionTracePanel({
  title,
  steps,
}: {
  title?: string;
  steps: TraceStep[];
}) {
  const { locale, viewMode } = useGuide();
  const [expandedStepId, setExpandedStepId] = useState<string | null>(null);
  const labels = TRANSLATIONS[locale].guide;

  if (!steps || steps.length === 0) return null;

  return (
    <section
      data-tour="tour-trace-panel"
      aria-label={labels.whatJustHappenedTitle}
      className="rounded-3xl border border-black/10 bg-white p-5 shadow-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-[#E8F1FE] text-[#2756D9]">
            <Activity className="h-3.5 w-3.5" aria-hidden="true" />
          </span>
          <div>
            <h3 className="text-sm font-bold text-[#111315]">
              {title ?? labels.whatJustHappenedTitle}
            </h3>
            <p className="text-[11px] text-[#5C626E]">
              Click any pipeline step to inspect why the system reached this result.
            </p>
          </div>
        </div>
        <span className="rounded-full bg-[#F7F8FA] px-2.5 py-1 font-mono text-[10px] font-semibold text-[#5C626E]">
          {steps.reduce((acc, s) => acc + s.timingMs, 0).toFixed(2)} ms total
        </span>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {steps.map((step, index) => {
          const isOpen = expandedStepId === step.id;
          const badgeTone =
            step.status === "blocked"
              ? "bg-[#FCEAE8] text-[#B42318]"
              : step.status === "warning"
              ? "bg-[#FEF4D4] text-[#916A00]"
              : "bg-[#E6F7EE] text-[#115E34]";

          return (
            <div
              key={step.id}
              className="rounded-2xl border border-black/10 bg-[#F7F8FA] p-3 transition hover:border-black/20"
            >
              <button
                type="button"
                aria-expanded={isOpen}
                onClick={() => setExpandedStepId(isOpen ? null : step.id)}
                className="flex w-full items-start justify-between gap-2 text-left"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <span className="inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-[#111315] text-[10px] font-bold text-white">
                      {index + 1}
                    </span>
                    <span className="text-xs font-bold text-[#111315]">{step.stage}</span>
                    <span className={`rounded-full px-1.5 py-0.5 font-mono text-[10px] font-semibold ${badgeTone}`}>
                      {step.timingMs.toFixed(1)}ms
                    </span>
                  </div>
                  <p className="mt-1.5 text-xs leading-snug text-[#3A3F47]">{step.summary}</p>
                </div>
                {isOpen ? (
                  <ChevronDown className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#5C626E]" aria-hidden="true" />
                ) : (
                  <ChevronRight className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#5C626E]" aria-hidden="true" />
                )}
              </button>

              {isOpen && (
                <div className="mt-2.5 rounded-xl border border-black/10 bg-white p-2.5 text-[11px] text-[#3A3F47]">
                  <div className="mb-1 flex items-center gap-1 font-semibold text-[#111315]">
                    {step.status === "ok" ? (
                      <CheckCircle2 className="h-3 w-3 text-[#115E34]" aria-hidden="true" />
                    ) : (
                      <ShieldAlert className="h-3 w-3 text-[#B42318]" aria-hidden="true" />
                    )}
                    <span>{viewMode === "technical" ? "Step Detail / Telemetry" : "Why this step ran"}</span>
                  </div>
                  <p className="leading-relaxed">{step.details}</p>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}
