"use client";

import React from "react";
import Link from "next/link";
import { ArrowRight, BookOpen, HelpCircle } from "lucide-react";
import { useGuide } from "@/components/guide/GuideContext";
import { TRANSLATIONS, type Locale } from "@/lib/i18n";

export function FloatingCraftNav({
  activeRoute = "home",
}: {
  activeRoute?: "home" | "workspace" | "glossary";
}) {
  const { locale, setLocale, viewMode, setViewMode, setShowOnboarding } = useGuide();
  const labels = TRANSLATIONS[locale].guide;

  return (
    <div className="sticky top-3 z-40 mx-auto flex max-w-6xl justify-center px-3 sm:px-4">
      <nav
        aria-label="Primary Navigation"
        className="flex w-full flex-wrap items-center justify-between gap-2 rounded-3xl border border-black/[0.08] bg-white/95 px-3 py-1.5 shadow-[0_10px_30px_rgba(17,19,21,0.08)] backdrop-blur-md lg:flex-nowrap lg:rounded-full"
      >
        <Link href="/" className="flex shrink-0 items-center gap-2 pl-1">
          <span className="flex h-6 w-6 items-center justify-center rounded-md bg-[#111315] text-[11px] font-bold text-white">
            V
          </span>
          <span className="whitespace-nowrap text-sm font-bold tracking-tight text-[#111315]">
            VitalMind
          </span>
        </Link>

        <div className="hidden items-center gap-3.5 whitespace-nowrap text-xs font-medium text-[#5C626E] lg:flex">
          <Link href="/#vitalsense" className="transition hover:text-[#111315]">
            VitalSense
          </Link>
          <Link href="/#pricemind" className="transition hover:text-[#111315]">
            PriceMind
          </Link>
          <Link href="/#lab-bridge" className="transition hover:text-[#111315]">
            Lab Bridge
          </Link>
          <Link href="/#models" className="transition hover:text-[#111315]">
            Benchmarks
          </Link>
          <Link
            href="/glossary"
            data-tour="tour-glossary-link"
            className={`inline-flex items-center gap-1 transition hover:text-[#111315] ${
              activeRoute === "glossary" ? "font-semibold text-[#111315]" : ""
            }`}
          >
            <BookOpen className="h-3 w-3" aria-hidden="true" />
            <span>{labels.glossaryNav}</span>
          </Link>
        </div>

        <div className="flex max-w-full flex-wrap items-center gap-1.5">
          <Link
            href="/glossary"
            className="inline-flex items-center gap-1 rounded-full border border-black/10 bg-[#F7F8FA] px-2.5 py-1 text-[11px] font-semibold text-[#111315] transition hover:bg-[#ECEEF2] lg:hidden"
          >
            <BookOpen className="h-3 w-3" aria-hidden="true" />
            <span>{labels.glossaryNav}</span>
          </Link>
          <div
            data-tour="tour-view-toggle"
            role="group"
            aria-label="Explanation complexity toggle"
            className="inline-flex rounded-full border border-black/10 bg-[#F7F8FA] p-0.5 text-[11px] font-semibold"
          >
            <button
              type="button"
              onClick={() => setViewMode("simple")}
              aria-pressed={viewMode === "simple"}
              className={`rounded-full px-2.5 py-1 transition ${
                viewMode === "simple"
                  ? "bg-[#111315] text-white"
                  : "text-[#5C626E] hover:text-[#111315]"
              }`}
            >
              {labels.simpleView}
            </button>
            <button
              type="button"
              onClick={() => setViewMode("technical")}
              aria-pressed={viewMode === "technical"}
              className={`rounded-full px-2.5 py-1 transition ${
                viewMode === "technical"
                  ? "bg-[#111315] text-white"
                  : "text-[#5C626E] hover:text-[#111315]"
              }`}
            >
              {labels.technicalView}
            </button>
          </div>

          <select
            aria-label="Guide language"
            value={locale}
            onChange={(e) => setLocale(e.target.value as Locale)}
            className="rounded-full border border-black/10 bg-[#F7F8FA] px-2 py-1 text-[11px] font-semibold text-[#111315]"
          >
            <option value="en">EN</option>
            <option value="hi">HI</option>
            <option value="kn">KN</option>
            <option value="ur">UR</option>
          </select>

          <button
            type="button"
            onClick={() => setShowOnboarding(true)}
            aria-label={labels.replayTourBtn}
            className="inline-flex items-center gap-1 rounded-full border border-black/10 bg-[#F7F8FA] px-2.5 py-1 text-[11px] font-semibold text-[#111315] transition hover:bg-[#ECEEF2]"
          >
            <HelpCircle className="h-3 w-3" aria-hidden="true" />
            <span>{labels.replayTourBtn}</span>
          </button>

          {activeRoute !== "workspace" ? (
            <Link
              href="/workspace"
              data-tour="tour-open-workspace"
              className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-full bg-[#111315] px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-[#2A2D34]"
            >
              <span>Open Workspace</span>
              <ArrowRight className="h-3 w-3" aria-hidden="true" />
            </Link>
          ) : (
            <Link
              href="/"
              className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border border-black/10 bg-[#F7F8FA] px-3 py-1.5 text-xs font-semibold text-[#111315] transition hover:bg-[#ECEEF2]"
            >
              Overview
            </Link>
          )}
        </div>
      </nav>
    </div>
  );
}
