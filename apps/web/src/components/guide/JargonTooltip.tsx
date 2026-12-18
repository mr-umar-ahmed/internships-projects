"use client";

import React, { useEffect, useId, useRef, useState } from "react";
import Link from "next/link";
import { HelpCircle } from "lucide-react";
import { GLOSSARY_MAP } from "@/lib/glossary";
import { useGuide } from "@/components/guide/GuideContext";

export function JargonTooltip({
  termId,
  children,
}: {
  termId: string;
  children?: React.ReactNode;
}) {
  const { locale, eli12 } = useGuide();
  const [hovered, setHovered] = useState(false);
  const [pinned, setPinned] = useState(false);
  const containerRef = useRef<HTMLSpanElement | null>(null);
  const tooltipId = useId();
  const entry = GLOSSARY_MAP[termId];

  const open = pinned || hovered;

  useEffect(() => {
    if (!pinned) return;
    function handleOutside(event: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setPinned(false);
        setHovered(false);
      }
    }
    function handleEsc(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setPinned(false);
        setHovered(false);
      }
    }
    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("keydown", handleEsc);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("keydown", handleEsc);
    };
  }, [pinned]);

  if (!entry) {
    return <>{children ?? termId}</>;
  }

  const localizedHint =
    locale === "hi" && entry.hiShort
      ? entry.hiShort
      : locale === "kn" && entry.knShort
      ? entry.knShort
      : null;

  return (
    <span
      ref={containerRef}
      className="relative inline-flex items-center gap-1"
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
    >
      <span className="border-b border-dotted border-black/40">{children ?? entry.shortLabel}</span>
      <button
        type="button"
        aria-label={`Explain ${entry.shortLabel}`}
        aria-expanded={open}
        aria-describedby={open ? tooltipId : undefined}
        onClick={(e) => {
          e.stopPropagation();
          setPinned((prev) => !prev);
        }}
        className="inline-flex h-4 w-4 items-center justify-center rounded-full bg-black/10 text-[#5C626E] transition hover:bg-[#111315] hover:text-white focus:outline-none focus:ring-2 focus:ring-[#111315]"
      >
        <HelpCircle className="h-3 w-3" aria-hidden="true" />
      </button>

      {open && (
        <span
          id={tooltipId}
          role="tooltip"
          className="absolute bottom-full left-0 z-50 mb-2 w-64 max-w-[calc(100vw-2rem)] rounded-2xl border border-black/15 bg-white p-3.5 text-left text-xs text-[#111315] shadow-[0_14px_34px_rgba(17,19,21,0.16)] sm:left-1/2 sm:w-72 sm:-translate-x-1/2"
        >
          <span className="block font-bold text-[#111315]">{entry.term}</span>
          <span className="mt-1 block leading-relaxed text-[#3A3F47]">
            {eli12 ? entry.eli12 : entry.simple}
          </span>
          {localizedHint && (
            <span className="mt-1.5 block rounded-lg bg-[#F7F8FA] px-2 py-1 text-[11px] text-[#3A3F47]">
              {localizedHint}
            </span>
          )}
          <span className="mt-1.5 block text-[11px] text-[#5C626E]">
            <strong className="font-semibold text-[#111315]">Example:</strong> {entry.example}
          </span>
          <Link
            href={`/glossary#${entry.id}`}
            onClick={() => {
              setPinned(false);
              setHovered(false);
            }}
            className="mt-2 inline-flex font-semibold text-[#2756D9] hover:underline"
          >
            Read more in Glossary -&gt;
          </Link>
        </span>
      )}
    </span>
  );
}
