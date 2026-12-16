import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("next/link", () => ({
  default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...rest}>
      {children}
    </a>
  ),
}));

import CraftEditorialHomePage from "@/app/page";
import { runLabSlotQuote, runVitalSenseAssessment } from "@/lib/apiClient";

describe("Craft Editorial UI & API Client Fallback", () => {
  it("renders Craft sky hero, VitalSense showcase, and interactive model benchmark cards", () => {
    render(<CraftEditorialHomePage />);
    expect(
      screen.getByText(/Your calm workspace for healthcare AI and smart pricing/i)
    ).toBeInTheDocument();
    expect(screen.getAllByText(/Not a Medical Device/i).length).toBeGreaterThanOrEqual(2);

    const sacButton = screen.getByRole("button", { name: /Constrained SAC/i });
    fireEvent.click(sacButton);
    expect(screen.getByText(/Stable-Baselines3 SAC projected strictly inside Legal MRP/i)).toBeInTheDocument();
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
