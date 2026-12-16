export const DEFAULT_API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000";

export type BackendMode = "live" | "demo_fallback";

export interface MonitoringStatusResponse {
  mode: BackendMode;
  any_model_degraded: boolean;
  degraded_models: string[];
  banner_message: string | null;
  cache_backend?: string;
  recorded_spans?: number;
  models: Array<{
    name: string;
    champion_version: string;
    previous_version: string;
    drift_status: string;
  }>;
}

export interface ShapItem {
  feature: string;
  value: number;
  attribution: number;
}

export interface VitalSenseAssessmentResponse {
  mode: BackendMode;
  model_source: string;
  risk_probability: number;
  uncertainty_std: number;
  defer_to_clinician: boolean;
  triage: {
    level: "routine" | "see_doctor_soon" | "urgent";
    reasons: string[];
  };
  prevention_plan: {
    habits: Array<{ title: string; guideline: string; target: string }>;
  };
  patient_explanation: {
    headline: string;
    summary_text: string;
  };
  attributions: ShapItem[];
}

export interface PriceMindQuoteResponse {
  mode: BackendMode;
  model_source: string;
  final_price: number;
  was_clamped: boolean;
  triggered_rules: string[];
  requires_human_approval: boolean;
  summary: string;
  elasticity_curve: Array<{
    price: number;
    expected_demand: number;
    expected_profit: number;
  }>;
}

export interface LabSlotQuoteResponse {
  mode: BackendMode;
  quoted_price_inr: number;
  total_discount_pct: number;
  off_peak_discount_pct: number;
  bundle_discount_pct: number;
  reagent_expiry_discount_pct: number;
  load_balance_action: string;
}

async function fetchDemoJwt(baseUrl: string, role: string): Promise<string> {
  const res = await fetch(`${baseUrl}/api/v1/auth/demo-token`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username: `web_${role}`, role }),
  });
  if (!res.ok) throw new Error(`Auth error ${res.status}`);
  const data = (await res.json()) as { access_token: string };
  return data.access_token;
}

export async function checkBackendHealth(baseUrl: string): Promise<MonitoringStatusResponse> {
  try {
    const res = await fetch(`${baseUrl}/api/v1/monitoring/status`, { cache: "no-store" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const body = await res.json();
    return { mode: "live", ...body };
  } catch {
    return {
      mode: "demo_fallback",
      any_model_degraded: false,
      degraded_models: [],
      banner_message: null,
      cache_backend: "offline_demo",
      models: [
        {
          name: "vitalsense_multitask",
          champion_version: "2",
          previous_version: "1",
          drift_status: "healthy",
        },
        {
          name: "pricemind_sac_constrained",
          champion_version: "3",
          previous_version: "2",
          drift_status: "healthy",
        },
      ],
    };
  }
}

export async function runVitalSenseAssessment(
  baseUrl: string,
  params: {
    patientId: string;
    ageYears: number;
    sbp: number;
    dbp: number;
    glucose: number;
    bmi: number;
  }
): Promise<VitalSenseAssessmentResponse> {
  try {
    const token = await fetchDemoJwt(baseUrl, "doctor");
    const headers = {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    };
    await fetch(`${baseUrl}/api/v1/vitalsense/consent`, {
      method: "POST",
      headers,
      body: JSON.stringify({
        patient_id: params.patientId,
        purpose: "risk_screening_demo",
        granted: true,
      }),
    });

    const res = await fetch(`${baseUrl}/api/v1/vitalsense/assess`, {
      method: "POST",
      headers,
      body: JSON.stringify({
        patient_id: params.patientId,
        age_years: params.ageYears,
        sex: "female",
        bmi: params.bmi,
        consent_granted: true,
        vitals: [
          {
            patient_id: params.patientId,
            recorded_at: new Date().toISOString(),
            systolic_bp_mmhg: params.sbp,
            diastolic_bp_mmhg: params.dbp,
            glucose_mg_dl: params.glucose,
            spo2_pct: 97.0,
            heart_rate_bpm: 76.0,
          },
        ],
      }),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    const attrs: ShapItem[] = data.patient_explanation?.top_drivers ?? [
      { feature: "glucose_mg_dl", value: params.glucose, attribution: 0.14 },
      { feature: "systolic_bp_mmhg", value: params.sbp, attribution: 0.11 },
      { feature: "bmi", value: params.bmi, attribution: 0.06 },
    ];
    return {
      mode: "live",
      model_source: data.model_source ?? "onnx_int8",
      risk_probability: data.risk_probability,
      uncertainty_std: data.uncertainty_std,
      defer_to_clinician: data.defer_to_clinician,
      triage: data.triage,
      prevention_plan: data.prevention_plan,
      patient_explanation: data.patient_explanation,
      attributions: attrs,
    };
  } catch {
    const logit =
      -0.4 +
      0.03 * (params.ageYears - 45) +
      0.025 * (params.sbp - 125) +
      0.022 * (params.glucose - 115) +
      0.08 * (params.bmi - 25);
    const prob = Number((1 / (1 + Math.exp(-logit))).toFixed(4));
    const std = Number((0.04 + 0.12 * (1 - Math.abs(2 * prob - 1))).toFixed(4));
    const defer = std > 0.13 || (prob >= 0.4 && prob <= 0.6);
    const level: "routine" | "see_doctor_soon" | "urgent" =
      params.sbp >= 180 || params.glucose >= 300
        ? "urgent"
        : params.sbp >= 140 || params.glucose >= 180 || prob >= 0.5 || defer
          ? "see_doctor_soon"
          : "routine";
    return {
      mode: "demo_fallback",
      model_source: "browser_preview_fallback",
      risk_probability: prob,
      uncertainty_std: std,
      defer_to_clinician: defer,
      triage: {
        level,
        reasons: ["Computed locally while FastAPI gateway is offline."],
      },
      prevention_plan: {
        habits: [
          { title: "Sodium Moderation", guideline: "WHO", target: "< 5g salt/day" },
          { title: "Daily Movement", guideline: "ICMR-NIN", target: "30 min brisk walk" },
          { title: "Glycemic Timing", guideline: "ADA", target: "Post-meal glucose check" },
        ],
      },
      patient_explanation: {
        headline: "Educational screening estimate",
        summary_text: `Screening score ${(prob * 100).toFixed(1)}% (BP ${params.sbp} mmHg, Glucose ${params.glucose} mg/dL). Not a medical device.`,
      },
      attributions: [
        {
          feature: "glucose_mg_dl",
          value: params.glucose,
          attribution: Number((0.0055 * (params.glucose - 115)).toFixed(4)),
        },
        {
          feature: "systolic_bp_mmhg",
          value: params.sbp,
          attribution: Number((0.0062 * (params.sbp - 125)).toFixed(4)),
        },
        {
          feature: "bmi",
          value: params.bmi,
          attribution: Number((0.02 * (params.bmi - 25)).toFixed(4)),
        },
      ],
    };
  }
}

export async function runPriceMindQuote(
  baseUrl: string,
  params: {
    skuId: string;
    currentPrice: number;
    baseCost: number;
    mrpCap: number;
    competitorPrice: number;
    inventory: number;
    seasonality: "regular" | "weekend" | "diwali_peak" | "clearance";
  }
): Promise<PriceMindQuoteResponse> {
  try {
    const token = await fetchDemoJwt(baseUrl, "seller");
    const res = await fetch(`${baseUrl}/api/v1/pricemind/quote`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        event: {
          event_id: `evt_${Date.now()}`,
          timestamp: new Date().toISOString(),
          sku_id: params.skuId,
          category: "electronics",
          base_cost: params.baseCost,
          mrp_cap: params.mrpCap,
          current_price: params.currentPrice,
          competitor_price: params.competitorPrice,
          inventory_on_hand: params.inventory,
          seasonality_tag: params.seasonality,
        },
        competitor_history: [
          params.competitorPrice - 20,
          params.competitorPrice - 5,
          params.competitorPrice + 10,
        ],
        hours_since_last_change: 48,
      }),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    return {
      mode: "live",
      model_source: data.model_source ?? "lightgbm_quantile",
      final_price: data.guardrails.final_price,
      was_clamped: data.guardrails.was_clamped,
      triggered_rules: data.guardrails.triggered_rules,
      requires_human_approval: data.guardrails.requires_human_approval,
      summary: data.explanation.summary,
      elasticity_curve: data.elasticity_curve,
    };
  } catch {
    const mult = params.seasonality === "diwali_peak" ? 1.12 : params.seasonality === "clearance" ? 0.88 : 1.02;
    const raw = params.currentPrice * mult;
    const finalPrice = Number(
      Math.min(params.mrpCap, Math.max(params.baseCost * 1.12, raw)).toFixed(2)
    );
    const curve = [700, 800, 900, 1000, 1100, 1200, 1300, 1400].map((p) => {
      const demand = 18 * Math.pow(950 / p, 1.6);
      return {
        price: p,
        expected_demand: Number(demand.toFixed(1)),
        expected_profit: Number(((p - params.baseCost) * demand).toFixed(0)),
      };
    });
    return {
      mode: "demo_fallback",
      model_source: "browser_preview_fallback",
      final_price: finalPrice,
      was_clamped: finalPrice !== raw,
      triggered_rules: finalPrice >= params.mrpCap ? ["mrp_cap"] : [],
      requires_human_approval: Math.abs(finalPrice - params.currentPrice) / params.currentPrice > 0.1,
      summary: `Preview fallback priced ${params.skuId} at ₹${finalPrice} (MRP capped at ₹${params.mrpCap}).`,
      elasticity_curve: curve,
    };
  }
}

export async function runLabSlotQuote(
  baseUrl: string,
  params: {
    slotUtilPct: number;
    bundleSize: number;
    reagentDays: number;
    basePriceInr: number;
  }
): Promise<LabSlotQuoteResponse> {
  try {
    const token = await fetchDemoJwt(baseUrl, "seller");
    const res = await fetch(`${baseUrl}/api/v1/lab-pricing/quote`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        slot_id: `slot_${params.slotUtilPct}`,
        test_package_code: "HBA1C_LIPID_PANEL",
        slot_start_utc: "2026-06-01T13:00:00Z",
        slot_utilization_ratio: params.slotUtilPct / 100,
        is_bundle: params.bundleSize > 1,
        bundle_size: params.bundleSize,
        reagent_days_to_expiry: params.reagentDays,
        base_price_inr: params.basePriceInr,
        mrp_cap_inr: params.basePriceInr * 1.4,
      }),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    return { mode: "live", ...data };
  } catch {
    const offPeak = params.slotUtilPct < 45 ? 15 : 0;
    const bundle = Math.min(12, 4 * (params.bundleSize - 1));
    const expiry = params.reagentDays <= 10 ? 10 : 0;
    const totalDisc = Math.min(35, offPeak + bundle + expiry);
    return {
      mode: "demo_fallback",
      quoted_price_inr: Math.round(params.basePriceInr * (1 - totalDisc / 100)),
      total_discount_pct: totalDisc,
      off_peak_discount_pct: offPeak,
      bundle_discount_pct: bundle,
      reagent_expiry_discount_pct: expiry,
      load_balance_action: params.slotUtilPct < 45 ? "strong_offpeak_reagent_incentive" : "standard_catalog_rate",
    };
  }
}

export async function triggerGatewayDriftSimulation(
  baseUrl: string,
  modelName: string,
  degrade: boolean
): Promise<void> {
  try {
    const token = await fetchDemoJwt(baseUrl, "admin");
    const refRows = Array.from({ length: 30 }, (_, i) => ({
      systolic_bp: 118 + (i % 7),
      glucose: 95 + (i % 10),
    }));
    const curRows = degrade
      ? Array.from({ length: 30 }, (_, i) => ({
          systolic_bp: 175 + (i % 7),
          glucose: 245 + (i % 10),
        }))
      : refRows;

    await fetch(`${baseUrl}/api/v1/monitoring/drift-check`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        model_name: modelName,
        reference_rows: refRows,
        current_rows: curRows,
        degraded_share_threshold: 0.35,
      }),
    });
  } catch {
    // Handled gracefully by local React state in preview mode
  }
}
