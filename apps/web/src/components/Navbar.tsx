"use client";

import React from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";

export function FloatingCraftNav({
  activeRoute = "home",
}: {
  activeRoute?: "home" | "workspace";
}) {
  return (
    <div className="sticky top-3 z-40 mx-auto flex max-w-4xl justify-center px-4">
      <nav
        aria-label="Primary Navigation"
        className="flex w-full items-center justify-between gap-2 rounded-full border border-black/[0.08] bg-white/95 px-3 py-1.5 shadow-[0_10px_30px_rgba(17,19,21,0.08)] backdrop-blur-md"
      >
        <Link href="/" className="flex items-center gap-2 pl-1.5">
          <span className="flex h-6 w-6 items-center justify-center rounded-md bg-[#111315] text-[11px] font-bold text-white">
            V
          </span>
          <span className="text-sm font-bold tracking-tight text-[#111315]">VitalMind</span>
        </Link>

        <div className="hidden items-center gap-5 text-xs font-medium text-[#5C626E] sm:flex">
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
        </div>

        {activeRoute === "home" ? (
          <Link
            href="/workspace"
            className="inline-flex items-center gap-1.5 rounded-full bg-[#111315] px-4 py-1.5 text-xs font-semibold text-white transition hover:bg-[#2A2D34]"
          >
            <span>Open Workspace</span>
            <ArrowRight className="h-3 w-3" aria-hidden="true" />
          </Link>
        ) : (
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 rounded-full border border-black/10 bg-[#F7F8FA] px-4 py-1.5 text-xs font-semibold text-[#111315] transition hover:bg-[#ECEEF2]"
          >
            Back to Overview
          </Link>
        )}
      </nav>
    </div>
  );
}
