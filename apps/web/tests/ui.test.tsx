import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("next/link", () => ({
  default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}));

vi.mock("driver.js", () => ({
  driver: vi.fn(() => ({
    drive: vi.fn(),
  })),
}));

import CraftEditorialHomePage from "@/app/page";
import GlossaryPage from "@/app/glossary/page";
import WorkspacePage from "@/app/workspace/page";
import { GuideProvider } from "@/components/guide/GuideContext";
import { JargonTooltip } from "@/components/guide/JargonTooltip";
import { OnboardingModal } from "@/components/guide/OnboardingModal";
import { ProgressChecklist } from "@/components/guide/ProgressChecklist";
import { runLabSlotQuote, runVitalSenseAssessment } from "@/lib/apiClient";

describe("Craft Editorial UI & API Client Fallback", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it("renders Craft sky hero, VitalSense showcase, and interactive model benchmark cards", () => {
    render(<CraftEditorialHomePage />);
    expect(
      screen.getByText(/Your calm workspace for healthcare AI and smart pricing/i)
    ).toBeInTheDocument();
    expect(screen.getAllByText(/Not a Medical Device/i).length).toBeGreaterThanOrEqual(2);

    const sacButton = screen.getByRole("button", { name: /Constrained SAC/i });
    fireEvent.click(sacButton);
    expect(
      screen.getByText(/Stable-Baselines3 SAC projected strictly inside Legal MRP/i)
    ).toBeInTheDocument();
    expect(screen.getByText(/Simulated ₹298,284 revenue balance/i)).toBeInTheDocument();
  });

  it("falls back cleanly when local FastAPI gateway is unreachable", async () => {
    const vs = await runVitalSenseAssessment("http://127.0.0.1:59999", {
      patientId: "test_p1",
      ageYears: 52,
      sbp: 185,
      dbp: 100,
      glucose: 190,
      bmi: 28,
    });
    expect(vs.mode).toBe("demo_fallback");
    expect(vs.triage.level).toBe("urgent");

    const lab = await runLabSlotQuote("http://127.0.0.1:59999", {
      slotUtilPct: 20,
      bundleSize: 3,
      reagentDays: 5,
      basePriceInr: 1000,
    });
    expect(lab.mode).toBe("demo_fallback");
    expect(lab.quoted_price_inr).toBeLessThan(1000);
  });
});

describe("Phase B Guided Interface Layer", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it("shows OnboardingModal role cards on first visit and dismisses cleanly", () => {
    render(
      <GuideProvider>
        <OnboardingModal />
        <CraftEditorialHomePage />
      </GuideProvider>
    );

    expect(screen.getByText(/What do you want to try\?/i)).toBeInTheDocument();
    expect(screen.getByText(/I'm a Patient/i)).toBeInTheDocument();
    expect(screen.getByText(/I'm a Doctor/i)).toBeInTheDocument();
    expect(screen.getByText(/I run a Shop/i)).toBeInTheDocument();
    expect(screen.getByText(/I run a Lab/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Explore on my own/i }));
    expect(screen.queryByText(/What do you want to try\?/i)).not.toBeInTheDocument();
  });

  it("switches Simple vs Technical mode and Hindi/Kannada guide text", () => {
    window.localStorage.setItem("vitalmind_guide_v1", JSON.stringify({ onboarded: true }));
    render(
      <GuideProvider>
        <CraftEditorialHomePage />
      </GuideProvider>
    );

    // Default Simple view & English WhatIsThis
    expect(screen.getByText(/What is VitalMind\?/i)).toBeInTheDocument();
    expect(screen.queryByText(/^Raw:/i)).not.toBeInTheDocument();

    // Switch to Technical view
    fireEvent.click(screen.getByRole("button", { name: /Technical/i }));
    expect(screen.getByText(/^Raw:/i)).toBeInTheDocument();

    // Switch language to Hindi, then Kannada
    const langSelect = screen.getByLabelText(/Guide language/i);
    fireEvent.change(langSelect, { target: { value: "hi" } });
    expect(screen.getByText(/VitalMind क्या है\?/i)).toBeInTheDocument();

    fireEvent.change(langSelect, { target: { value: "kn" } });
    expect(screen.getByText(/VitalMind ಎಂದರೇನು\?/i)).toBeInTheDocument();
  });

  it("opens JargonTooltip inline explanation on click even after hover", () => {
    render(
      <GuideProvider>
        <JargonTooltip termId="conformal">Conformal Action</JargonTooltip>
      </GuideProvider>
    );

    const helpBtn = screen.getByRole("button", { name: /Explain Conformal Deferral/i });
    fireEvent.mouseEnter(helpBtn);
    fireEvent.click(helpBtn);
    expect(screen.getByRole("tooltip")).toHaveTextContent(
      /refuses to guess on borderline patients/i
    );
  });

  it("filters GlossaryPage terms and toggles Explain like I'm 12", () => {
    window.localStorage.setItem("vitalmind_guide_v1", JSON.stringify({ onboarded: true }));
    render(
      <GuideProvider>
        <GlossaryPage />
      </GuideProvider>
    );

    expect(screen.getByText(/Plain-English Glossary/i)).toBeInTheDocument();

    const search = screen.getByPlaceholderText(/Search AUROC, Conformal, SHAP/i);
    fireEvent.change(search, { target: { value: "SHAP" } });
    expect(screen.getByText(/SHAP \(Feature Attribution\)/i)).toBeInTheDocument();
    expect(screen.queryByText(/Legal MRP Cap/i)).not.toBeInTheDocument();

    const eliSwitch = screen.getByRole("switch", { name: /Explain like I'm 12/i });
    fireEvent.click(eliSwitch);
    expect(screen.getByText(/Like a scorecard that splits your final grade/i)).toBeInTheDocument();
  });

  it("renders Workspace WhatIsThis, Browser demo badge, What just happened trace, and Checklist progress", async () => {
    window.localStorage.setItem("vitalmind_guide_v1", JSON.stringify({ onboarded: true }));
    render(
      <GuideProvider>
        <WorkspacePage />
        <ProgressChecklist />
      </GuideProvider>
    );

    expect(await screen.findByText(/Browser demo \(simulated\)/i)).toBeInTheDocument();
    expect(screen.getByText(/What is Patient Screening\?/i)).toBeInTheDocument();
    expect(await screen.findByText(/What just happened\?/i)).toBeInTheDocument();

    // Click step 1 of pipeline trace to expand details
    const stepButton = await screen.findByRole("button", { name: /Input.*Vitals read/i });
    fireEvent.click(stepButton);
    expect(
      screen.getByText(/Normalized clinical sliders into the typed PatientAssessment schema/i)
    ).toBeInTheDocument();

    // Trigger What-If (-30 Glucose) and confirm checklist advances
    fireEvent.click(screen.getByRole("button", { name: /What-If \(-30 Glucose\)/i }));
    expect(await screen.findByText(/2\/6/)).toBeInTheDocument();
  });
});
