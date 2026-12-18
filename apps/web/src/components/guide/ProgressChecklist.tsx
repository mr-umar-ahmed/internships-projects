"use client";

import React, { useState } from "react";
import Link from "next/link";
import { CheckCircle2, ChevronDown, ChevronUp, Circle, RotateCcw, Sparkles } from "lucide-react";
import { CHECKLIST_ITEMS, useGuide } from "@/components/guide/GuideContext";
import { TRANSLATIONS } from "@/lib/i18n";

export function ProgressChecklist() {
  const { checklist, locale, resetChecklist, markChecklistItem } = useGuide();
  const [expanded, setExpanded] = useState(false);
  const [hidden, setHidden] = useState(false);
  const t = TRANSLATIONS[locale].guide;

  const doneCount = CHECKLIST_ITEMS.filter((item) => checklist[item.id]).length;
  const total = CHECKLIST_ITEMS.length;
  const allDone = doneCount === total;

  if (hidden) {
    return null;
  }

  return (
    <aside
      aria-label="Feature exploration progress"
      className="fixed bottom-3 left-3 z-30 max-w-[295px]"
    >
      {!expanded ? (
        <div className="inline-flex items-center gap-1 rounded-full border border-black/15 bg-white/95 p-1 pr-2 text-xs font-semibold text-[#111315] shadow-[0_8px_24px_rgba(17,19,21,0.12)] backdrop-blur-md">
          <button
            type="button"
            onClick={() => setExpanded(true)}
            className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 transition hover:bg-[#F7F8FA]"
          >
            <Sparkles className="h-3.5 w-3.5 text-[#2756D9]" aria-hidden="true" />
            <span>{t.checklistTitle}</span>
            <span className="rounded-full bg-[#111315] px-2 py-0.5 font-mono text-[10px] text-white">
              {doneCount}/{total}
            </span>
            <ChevronUp className="h-3.5 w-3.5 text-[#5C626E]" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={() => setHidden(true)}
            aria-label="Hide progress widget"
            className="rounded-full px-1.5 py-0.5 text-[11px] text-[#5C626E] hover:bg-[#ECEEF2] hover:text-[#111315]"
          >
            ×
          </button>
        </div>
      ) : (
        <div className="w-[295px] rounded-2xl border border-black/10 bg-white/98 p-4 shadow-[0_14px_34px_rgba(17,19,21,0.14)] backdrop-blur-md">
          <div className="flex items-center justify-between gap-2">
            <div>
              <p className="text-xs font-bold text-[#111315]">{t.checklistTitle}</p>
              <p className="text-[11px] text-[#5C626E]">
                {allDone
                  ? "All guided demos explored!"
                  : `${doneCount} of ${total} demos tried`}
              </p>
            </div>
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={resetChecklist}
                title="Reset checklist"
                aria-label="Reset checklist progress"
                className="rounded-full p-1 text-[#5C626E] hover:bg-[#F7F8FA] hover:text-[#111315]"
              >
                <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
              <button
                type="button"
                onClick={() => setExpanded(false)}
                aria-label="Minimize checklist"
                className="rounded-full p-1 text-[#5C626E] hover:bg-[#F7F8FA] hover:text-[#111315]"
              >
                <ChevronDown className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          </div>

          <div className="mt-2.5 h-1.5 w-full overflow-hidden rounded-full bg-[#ECEEF2]">
            <div
              className="h-full rounded-full bg-[#111315] transition-all duration-300"
              style={{ width: `${Math.round((doneCount / total) * 100)}%` }}
            />
          </div>

          <ul className="mt-3 space-y-1.5">
            {CHECKLIST_ITEMS.map((item) => {
              const checked = checklist[item.id];
              return (
                <li key={item.id}>
                  <Link
                    href={item.href}
                    onClick={() => {
                      if (item.id === "glossary") {
                        markChecklistItem("glossary");
                      }
                    }}
                    className={`flex items-start gap-2 rounded-xl px-2.5 py-1.5 text-xs transition ${
                      checked
                        ? "bg-[#E6F7EE] text-[#115E34]"
                        : "bg-[#F7F8FA] text-[#111315] hover:bg-[#ECEEF2]"
                    }`}
                  >
                    {checked ? (
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#115E34]" aria-hidden="true" />
                    ) : (
                      <Circle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#5C626E]" aria-hidden="true" />
                    )}
                    <div>
                      <span className={`font-semibold ${checked ? "line-through opacity-80" : ""}`}>
                        {item.label}
                      </span>
                      <p className="text-[10px] text-[#5C626E]">{item.hint}</p>
                    </div>
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </aside>
  );
}
