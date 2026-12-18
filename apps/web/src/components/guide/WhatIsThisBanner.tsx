"use client";

import React from "react";
import { Compass, Lightbulb, MapPin } from "lucide-react";
import { useGuide } from "@/components/guide/GuideContext";
import { WHAT_IS_THIS_COPY, type GuideTabId } from "@/lib/guideCopy";
import { TRANSLATIONS } from "@/lib/i18n";

export function WhatIsThisBanner({ tab }: { tab: GuideTabId }) {
  const { locale } = useGuide();
  const content = WHAT_IS_THIS_COPY[locale]?.[tab] ?? WHAT_IS_THIS_COPY.en[tab];
  const labels = TRANSLATIONS[locale].guide;

  return (
    <section
      data-tour="tour-what-is-this"
      aria-label={content.title}
      className="rounded-2xl border border-black/10 bg-[#F7F8FA] p-4 sm:p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-[#111315] text-white">
            <Compass className="h-3.5 w-3.5" aria-hidden="true" />
          </span>
          <div>
            <p className="text-[10px] font-bold uppercase tracking-wider text-[#5C626E]">
              {labels.whatIsThisTag}
            </p>
            <h2 className="text-sm font-bold text-[#111315] sm:text-base">{content.title}</h2>
          </div>
        </div>
      </div>

      <p className="mt-2.5 text-xs leading-relaxed text-[#3A3F47] sm:text-sm">
        {content.summary}
      </p>

      <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
        <div className="flex items-start gap-2 rounded-xl border border-black/8 bg-white p-3">
          <Lightbulb className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#916A00]" aria-hidden="true" />
          <p className="text-xs leading-relaxed text-[#3A3F47]">
            <strong className="font-semibold text-[#111315]">{labels.analogyLabel}: </strong>
            {content.analogy}
          </p>
        </div>
        <div className="flex items-start gap-2 rounded-xl border border-black/8 bg-white p-3">
          <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#2756D9]" aria-hidden="true" />
          <p className="text-xs leading-relaxed text-[#3A3F47]">
            <strong className="font-semibold text-[#111315]">{labels.indiaWhyLabel}: </strong>
            {content.indiaWhy}
          </p>
        </div>
      </div>
    </section>
  );
}
