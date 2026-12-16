"""One-command platform demo exercising VitalSense, PriceMind, Bridge, Monitoring & API."""

from __future__ import annotations

import argparse
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import uvicorn
from fastapi.testclient import TestClient

from lab_demand_pricing import LabDemandPricingEngine, generate_synthetic_lab_slots
from platform_core.serving.gateway import create_platform_gateway


def run_end_to_end_demo(*, serve: bool = False, port: int = 8000) -> dict[str, object]:
    """Run an interactive end-to-end smoke walkthrough of all platform capabilities."""
    print("=" * 72)
    print("INTERNSHIPS ML PLATFORM DEMO (NOT A MEDICAL DEVICE)")
    print("=" * 72)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp_dir:
        db_url = f"sqlite:///{(Path(tmp_dir) / 'demo_platform.db').as_posix()}"
        app = create_platform_gateway(database_url=db_url)
        try:
            client = TestClient(app)

            # 1. Mint demo RBAC tokens
            doc_tok = client.post(
                "/api/v1/auth/demo-token",
                json={"username": "dr_demo", "role": "doctor"},
            ).json()["access_token"]
            seller_tok = client.post(
                "/api/v1/auth/demo-token",
                json={"username": "seller_demo", "role": "seller"},
            ).json()["access_token"]

            # 2. VitalSense: Consent -> Screening + Triage + SHAP -> FHIR Export -> Erasure
            client.post(
                "/api/v1/vitalsense/consent",
                headers={"Authorization": f"Bearer {doc_tok}"},
                json={
                    "patient_id": "DEMO-PAT-1",
                    "purpose": "risk_screening_demo",
                    "granted": True,
                },
            )
            vs_res = client.post(
                "/api/v1/vitalsense/assess",
                headers={"Authorization": f"Bearer {doc_tok}"},
                json={
                    "patient_id": "DEMO-PAT-1",
                    "age_years": 54,
                    "sex": "female",
                    "bmi": 28.4,
                    "consent_granted": True,
                    "vitals": [
                        {
                            "patient_id": "DEMO-PAT-1",
                            "recorded_at": datetime.now(UTC).isoformat(),
                            "systolic_bp_mmhg": 148.0,
                            "diastolic_bp_mmhg": 92.0,
                            "glucose_mg_dl": 172.0,
                            "spo2_pct": 97.0,
                            "heart_rate_bpm": 78.0,
                        }
                    ],
                },
            ).json()
            print(
                f"[VitalSense] risk={vs_res['risk_probability']} | "
                f"triage={vs_res['triage']['level']} | defer={vs_res['defer_to_clinician']}"
            )

            # 3. PriceMind: MRP Guardrails + Competitor Anomaly Screen + Shadow Mode
            pm_resp = client.post(
                "/api/v1/pricemind/quote",
                headers={"Authorization": f"Bearer {seller_tok}"},
                json={
                    "event": {
                        "event_id": "evt_demo_1",
                        "timestamp": datetime.now(UTC).isoformat(),
                        "sku_id": "SKU-DEMO-1",
                        "category": "electronics",
                        "base_cost": 650.0,
                        "mrp_cap": 1400.0,
                        "current_price": 980.0,
                        "competitor_price": 1030.0,
                        "inventory_on_hand": 28,
                        "seasonality_tag": "diwali_peak",
                    },
                    "competitor_history": [1000.0, 1015.0, 1020.0, 1025.0],
                    "hours_since_last_change": 72.0,
                    "shadow_candidate_price": 1050.0,
                },
            )
            pm_resp.raise_for_status()
            pm_res = pm_resp.json()
            print(
                f"[PriceMind] final_price=Rs {pm_res['guardrails']['final_price']} | "
                f"clamped={pm_res['guardrails']['was_clamped']} | "
                f"rules={pm_res['guardrails']['triggered_rules']}"
            )

            # 4. Bridge: Patient-Agnostic Diagnostic Lab Load Balancing
            lab_slots = generate_synthetic_lab_slots(num_days=3, seed=42)
            lab_plan = LabDemandPricingEngine().simulate_load_balancing(lab_slots)
            print(
                f"[LabBridge] slots={len(lab_plan.slot_quotes)} | "
                f"util_var={lab_plan.projected_utilization_variance_before:.5f}->"
                f"{lab_plan.projected_utilization_variance_after:.5f}"
            )

            # 5. Observability: Health, Monitoring Status & Prometheus Metrics
            mon = client.get("/api/v1/monitoring/status").json()
            prom = client.get("/metrics")
            print(
                f"[Observability] ready={client.get('/ready').status_code} | "
                f"spans={mon['recorded_spans']} | prom_bytes={len(prom.content)}"
            )

            summary = {
                "vitalsense_triage": vs_res["triage"]["level"],
                "pricemind_final_price": pm_res["guardrails"]["final_price"],
                "lab_slots_priced": len(lab_plan.slot_quotes),
                "monitoring_spans": mon["recorded_spans"],
            }
        finally:
            app.state.db_engine.dispose()

    if serve:
        print(f"\nStarting live gateway at http://127.0.0.1:{port} (Ctrl+C to stop)...")
        live_app = create_platform_gateway()
        uvicorn.run(live_app, host="127.0.0.1", port=port)

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run end-to-end platform demo.")
    parser.add_argument(
        "--serve",
        action="store_true",
        help="After running smoke walkthrough, keep live FastAPI server running on port 8000.",
    )
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    run_end_to_end_demo(serve=args.serve, port=args.port)


if __name__ == "__main__":
    main()
