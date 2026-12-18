"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ArrowRight, BookOpen, Search, Sparkles } from "lucide-react";
import { FloatingCraftNav } from "@/components/Navbar";
import { useGuide } from "@/components/guide/GuideContext";
import {
  GLOSSARY_ENTRIES,
  type GlossaryCategory,
  type GlossaryEntry,
} from "@/lib/glossary";

const CATEGORIES: ("All" | GlossaryCategory)[] = [
  "All",
  "VitalSense (Health)",
  "PriceMind (Pricing)",
  "Lab Bridge",
  "MLOps & Privacy",
];

function categoryTargetHref(category: GlossaryEntry["category"]): string {
  switch (category) {
    case "VitalSense (Health)":
      return "/workspace?tab=patient";
    case "PriceMind (Pricing)":
      return "/workspace?tab=seller";
    case "Lab Bridge":
      return "/workspace?tab=lab";
    case "MLOps & Privacy":
      return "/workspace?tab=mlops";
  }
}

export default function GlossaryPage() {
  const { eli12, setEli12, locale, markChecklistItem } = useGuide();
  const [query, setQuery] = useState("");
  const [selectedCategory, setSelectedCategory] = useState<"All" | GlossaryCategory>("All");

  useEffect(() => {
    markChecklistItem("glossary");
  }, [markChecklistItem]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return GLOSSARY_ENTRIES.filter((item) => {
      if (selectedCategory !== "All" && item.category !== selectedCategory) return false;
      if (!q) return true;
      return (
        item.term.toLowerCase().includes(q) ||
        item.shortLabel.toLowerCase().includes(q) ||
        item.simple.toLowerCase().includes(q) ||
        item.eli12.toLowerCase().includes(q) ||
        item.example.toLowerCase().includes(q)
      );
    });
  }, [query, selectedCategory]);

  return (
    <div className="min-h-screen bg-[#F7F8FA] text-[#111315]">
      <FloatingCraftNav activeRoute="glossary" />

      <main className="mx-auto max-w-5xl px-4 pb-24 pt-8 sm:px-6">
        <div className="rounded-3xl border border-black/10 bg-white p-6 shadow-sm sm:p-8">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="max-w-2xl">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#BDCEF9] px-3 py-1 text-[11px] font-semibold text-[#111315]">
                <BookOpen className="h-3.5 w-3.5" aria-hidden="true" />
                Zero-Jargon AI Guide
              </span>
              <h1 className="mt-3 text-3xl font-bold tracking-tight text-[#111315] sm:text-4xl">
                Plain-English Glossary
              </h1>
              <p className="mt-2 text-sm leading-relaxed text-[#5C626E]">
                Every healthcare, pricing, privacy, and reliability term in VitalMind explained in
                short everyday sentences—with real examples and Hindi / Kannada summaries.
              </p>
            </div>

            <button
              type="button"
              role="switch"
              aria-checked={eli12}
              onClick={() => setEli12(!eli12)}
              className={`inline-flex items-center gap-2 rounded-full border px-4 py-2 text-xs font-semibold transition ${
                eli12
                  ? "border-[#111315] bg-[#111315] text-white"
                  : "border-black/12 bg-[#FCE786] text-[#111315] hover:brightness-95"
              }`}
            >
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Explain like I&apos;m 12: {eli12 ? "ON" : "OFF"}</span>
            </button>
          </div>

          <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <label className="relative block w-full sm:max-w-[260px]">
              <span className="sr-only">Search glossary terms</span>
              <Search
                className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#5C626E]"
                aria-hidden="true"
              />
              <input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search AUROC, Conformal, SHAP, MRP..."
                className="w-full rounded-full border border-black/12 bg-[#F7F8FA] py-2 pl-10 pr-4 text-xs text-[#111315] placeholder:text-[#5C626E] focus:border-[#111315] focus:bg-white focus:outline-none"
              />
            </label>

            <div className="flex flex-wrap gap-1.5">
              {CATEGORIES.map((category) => (
                <button
                  key={category}
                  type="button"
                  onClick={() => setSelectedCategory(category)}
                  className={`rounded-full px-3 py-1.5 text-xs font-semibold transition ${
                    selectedCategory === category
                      ? "bg-[#111315] text-white"
                      : "border border-black/10 bg-[#F7F8FA] text-[#5C626E] hover:text-[#111315]"
                  }`}
                >
                  {category}
                </button>
              ))}
            </div>
          </div>
        </div>

        {filtered.length === 0 ? (
          <div className="mt-6 rounded-3xl border border-black/10 bg-white p-8 text-center">
            <p className="text-sm font-semibold text-[#111315]">
              No matching terms for &ldquo;{query}&rdquo;
            </p>
            <button
              type="button"
              onClick={() => {
                setQuery("");
                setSelectedCategory("All");
              }}
              className="mt-3 rounded-full bg-[#111315] px-4 py-1.5 text-xs font-semibold text-white"
            >
              Show all terms
            </button>
          </div>
        ) : (
          <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-2">
            {filtered.map((entry) => (
              <article
                key={entry.id}
                id={entry.id}
                className="flex flex-col justify-between rounded-3xl border border-black/10 bg-white p-6 shadow-sm"
              >
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="rounded-full bg-[#F7F8FA] px-2.5 py-0.5 text-[11px] font-semibold text-[#5C626E]">
                      {entry.category}
                    </span>
                    <span className="font-mono text-[10px] text-[#5C626E]">#{entry.id}</span>
                  </div>
                  <h2 className="mt-3 text-lg font-bold text-[#111315]">{entry.term}</h2>
                  <p className="mt-2 text-sm leading-relaxed text-[#3A3F47]">
                    {eli12 ? entry.eli12 : entry.simple}
                  </p>

                  {(locale === "hi" && entry.hiShort) || (locale === "kn" && entry.knShort) ? (
                    <p className="mt-2.5 rounded-xl bg-[#EEF2FF] px-3 py-2 text-xs text-[#111315]">
                      {locale === "hi" ? entry.hiShort : entry.knShort}
                    </p>
                  ) : null}

                  <div className="mt-3 rounded-2xl bg-[#F7F8FA] p-3 text-xs text-[#3A3F47]">
                    <strong className="font-semibold text-[#111315]">Concrete example: </strong>
                    {entry.example}
                  </div>
                </div>

                <div className="mt-4 flex items-center justify-between border-t border-black/10 pt-3">
                  <Link
                    href={categoryTargetHref(entry.category)}
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#2756D9] hover:underline"
                  >
                    <span>Try this live in Workspace</span>
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Link>
                </div>
              </article>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
