"use client";

import React, { Suspense } from "react";
import "driver.js/dist/driver.css";
import { GuideProvider } from "@/components/guide/GuideContext";
import { OnboardingModal } from "@/components/guide/OnboardingModal";
import { ProgressChecklist } from "@/components/guide/ProgressChecklist";

export function GuideProviders({ children }: { children: React.ReactNode }) {
  return (
    <Suspense fallback={<>{children}</>}>
      <GuideProvider>
        {children}
        <OnboardingModal />
        <ProgressChecklist />
      </GuideProvider>
    </Suspense>
  );
}
