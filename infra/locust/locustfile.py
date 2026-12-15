"""Locust load test exercising gateway health, auth, VitalSense, PriceMind, and metrics."""

from __future__ import annotations

from datetime import UTC, datetime

from locust import HttpUser, between, task


class PlatformGatewayUser(HttpUser):
    """Simulates mixed clinical & seller API traffic against local gateway."""

    wait_time = between(0.2, 0.8)
    _token: str = ""

    def on_start(self) -> None:
        resp = self.client.post(
            "/api/v1/auth/demo-token",
            json={"username": "locust_admin", "role": "admin"},
        )
        if resp.status_code == 200:
            self._token = str(resp.json().get("access_token", ""))

    @task(3)
    def check_health_and_monitoring(self) -> None:
        self.client.get("/health")
        self.client.get("/api/v1/monitoring/status")

    @task(2)
    def run_vitalsense_assess(self) -> None:
        if not self._token:
            return
        self.client.post(
            "/api/v1/vitalsense/assess",
            headers={"Authorization": f"Bearer {self._token}"},
            json={
                "patient_id": "locust_pat_1",
                "age_years": 52,
                "sex": "female",
                "bmi": 27.2,
                "consent_granted": True,
                "vitals": [
                    {
                        "patient_id": "locust_pat_1",
                        "recorded_at": datetime.now(UTC).isoformat(),
                        "systolic_bp_mmhg": 138.0,
                        "diastolic_bp_mmhg": 86.0,
                        "glucose_mg_dl": 144.0,
                        "spo2_pct": 97.0,
                        "heart_rate_bpm": 76.0,
                    }
                ],
            },
        )

    @task(2)
    def run_pricemind_quote(self) -> None:
        if not self._token:
            return
        self.client.post(
            "/api/v1/pricemind/quote",
            headers={"Authorization": f"Bearer {self._token}"},
            json={
                "event": {
                    "event_id": "evt_locust_1",
                    "timestamp": datetime.now(UTC).isoformat(),
                    "sku_id": "SKU-LOCUST-1",
                    "category": "electronics",
                    "base_cost": 650.0,
                    "mrp_cap": 1400.0,
                    "current_price": 980.0,
                    "competitor_price": 1020.0,
                    "inventory_on_hand": 40,
                },
                "proposed_price": 1010.0,
                "shadow_candidate_price": 1030.0,
            },
        )
