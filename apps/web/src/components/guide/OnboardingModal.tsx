"use client";

import React from "react";
import { ArrowRight, FlaskConical, HeartPulse, Store, Stethoscope, X } from "lucide-react";
import { TRANSLATIONS } from "@/lib/i18n";
import { useGuide, type TourRole } from "@/components/guide/GuideContext";

const ROLE_CARDS: {
  role: TourRole;
  title: string;
  subtitle: string;
  analogy: string;
  cardClass: string;
  Icon: React.ComponentType<{ className?: string }>;
}[] = [
  {
    role: "patient",
    title: "I'm a Patient",
    subtitle: "Check vitals, understand risk in plain words, and see what-if improvements.",
    analogy: "Includes Hindi, Kannada & Urdu guide + instant delete rights.",
    cardClass: "bg-[#E8F1FE] border-[#96B8F6] text-[#111315]",
    Icon: HeartPulse,
  },
  {
    role: "doctor",
    title: "I'm a Doctor",
    subtitle: "Inspect cases handed over by the AI safety gate + stripped clinic notes.",
    analogy: "Borderline patients defer cleanly to clinicians—never forced.",
    cardClass: "bg-[#FEF6D3] border-[#E8C958] text-[#111315]",
    Icon: Stethoscope,
  },
  {
    role: "seller",
    title: "I run a Shop",
    subtitle: "Test Diwali demand spikes while legally clamping below MRP caps.",
    analogy: "Zero regional pincode bias + automatic margin protection.",
    cardClass: "bg-[#E5F7EC] border-[#78CFA0] text-[#111315]",
    Icon: Store,
  },
  {
    role: "lab",
    title: "I run a Lab",
    subtitle: "Fill quiet afternoon slots & near-expiry test kits fairly.",
    analogy: "Hard safety ban against pricing by patient illness.",
    cardClass: "bg-[#F4F5F7] border-black/15 text-[#111315]",
    Icon: FlaskConical,
  },
];

export function OnboardingModal() {
  const { locale, showOnboarding, dismissOnboarding, startRoleTour } = useGuide();
  const t = TRANSLATIONS[locale].guide;

  if (!showOnboarding) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="onboarding-heading"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4 backdrop-blur-sm"
    >
      <div className="relative w-full max-w-2xl rounded-3xl border border-black/10 bg-white p-6 shadow-2xl sm:p-8">
        <button
          type="button"
          onClick={dismissOnboarding}
          aria-label="Close onboarding guide"
          className="absolute right-4 top-4 inline-flex h-8 w-8 items-center justify-center rounded-full border border-black/10 bg-[#F7F8FA] text-[#5C626E] transition hover:bg-[#ECEEF2] hover:text-[#111315]"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>

        <div className="pr-8">
          <span className="inline-flex items-center rounded-full bg-[#BDCEF9] px-3 py-1 text-[11px] font-semibold text-[#111315]">
            30-Second Guided Start · Browser Demo
          </span>
          <h2 id="onboarding-heading" className="mt-3 text-2xl font-bold tracking-tight text-[#111315]">
            {t.onboardingHeading}
          </h2>
          <p className="mt-1.5 text-sm text-[#5C626E]">{t.onboardingSub}</p>
        </div>

        <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-2">
          {ROLE_CARDS.map(({ role, title, subtitle, analogy, cardClass, Icon }) => (
            <button
              key={role}
              type="button"
              onClick={() => startRoleTour(role)}
              className={`group flex flex-col justify-between rounded-2xl border p-4 text-left transition hover:-translate-y-0.5 hover:shadow-md ${cardClass}`}
            >
              <div>
                <div className="flex items-center justify-between">
                  <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-white/90 text-[#111315] shadow-sm">
                    <Icon className="h-4 w-4" aria-hidden="true" />
                  </span>
                  <ArrowRight
                    className="h-4 w-4 text-[#111315]/60 transition group-hover:translate-x-0.5 group-hover:text-[#111315]"
                    aria-hidden="true"
                  />
                </div>
                <p className="mt-3 text-sm font-bold">{title}</p>
                <p className="mt-1 text-xs leading-relaxed text-[#3A3F47]">{subtitle}</p>
              </div>
              <p className="mt-2.5 text-[11px] font-medium text-[#5C626E]">{analogy}</p>
            </button>
          ))}
        </div>

        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-black/10 pt-4 text-xs text-[#5C626E]">
          <p>
            <strong className="font-semibold text-[#111315]">Safety reminder:</strong> Synthetic &amp; open data only — Not a Medical Device.
          </p>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => startRoleTour("overview")}
              className="rounded-full border border-black/15 bg-white px-3.5 py-1.5 font-semibold text-[#111315] transition hover:bg-[#F7F8FA]"
            >
              Quick Page Tour
            </button>
            <button
              type="button"
              onClick={dismissOnboarding}
              className="rounded-full bg-[#111315] px-4 py-1.5 font-semibold text-white transition hover:bg-[#2A2D34]"
            >
              {t.skipOnboarding}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
