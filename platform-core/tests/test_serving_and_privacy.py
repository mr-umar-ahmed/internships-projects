"""Tests for FastAPI serving base, JWT/RBAC auth, caching, and privacy utilities."""

from __future__ import annotations

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from platform_core.privacy import (
    check_k_anonymity,
    pseudonymize_columns,
    scrub_pii_text,
)
from platform_core.serving import (
    AuthConfig,
    InMemoryTTLCache,
    Role,
    TokenPayload,
    batch_items,
    build_protected_predict_router,
    create_access_token,
    create_base_app,
)


def test_auth_and_rbac_predict_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    test_secret = "unit-test-only-jwt-secret-key-2026"  # noqa: S105
    monkeypatch.setenv("JWT_SECRET_KEY", test_secret)
    auth_cfg = AuthConfig.from_env()

    app = create_base_app(title="test-ml-svc", version="0.1.0", auth_config=auth_cfg)
    app.include_router(
        build_protected_predict_router(
            auth_config=auth_cfg,
            allowed_roles=(Role.DOCTOR, Role.ADMIN),
            predict_fn=lambda payload, claims: {
                "actor": claims.sub,
                "role": claims.role.value,
                "score": float(payload.get("x", 0.0)) * 2.0,
            },
        )
    )

    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 200

    # Unauthenticated -> 401
    assert client.post("/predict", json={"x": 1.5}).status_code == 401

    # Patient role forbidden on doctor-only endpoint -> 403
    patient_tok = create_access_token(subject="pat-1", role=Role.PATIENT, secret_key=test_secret)
    assert (
        client.post(
            "/predict",
            json={"x": 1.5},
            headers={"Authorization": f"Bearer {patient_tok}"},
        ).status_code
        == 403
    )

    # Doctor role authorized -> 200
    doctor_tok = create_access_token(subject="doc-1", role=Role.DOCTOR, secret_key=test_secret)
    resp = client.post(
        "/predict",
        json={"x": 1.5},
        headers={"Authorization": f"Bearer {doctor_tok}"},
    )
    assert resp.status_code == 200
    assert resp.json()["score"] == 3.0


def test_ready_probe_503_and_missing_env_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        AuthConfig.from_env()

    app = create_base_app(title="unready-svc", ready_check=lambda: False)
    client = TestClient(app)
    assert client.get("/ready").status_code == 503


def test_in_memory_ttl_cache_and_batch_items() -> None:
    cache = InMemoryTTLCache()
    cache.set("k1", "v1", ttl_seconds=60)
    assert cache.get("k1") == "v1"
    cache.delete("k1")
    assert cache.get("k1") is None

    cache.set("expired", "val", ttl_seconds=-1)
    assert cache.get("expired") is None

    assert batch_items([1, 2, 3, 4, 5], max_batch_size=2) == [[1, 2], [3, 4], [5]]
    with pytest.raises(ValueError, match="max_batch_size"):
        batch_items([1], max_batch_size=0)


def test_privacy_scrubber_pseudonymizer_and_k_anonymity() -> None:
    raw = "Contact umar@example.com, phone +91 9876543210, ID 1234 5678 9012, PAN ABCDE1234F."
    scrubbed = scrub_pii_text(raw)
    assert "umar@example.com" not in scrubbed
    assert "9876543210" not in scrubbed
    assert "1234 5678 9012" not in scrubbed
    assert "ABCDE1234F" not in scrubbed

    df = pd.DataFrame(
        [
            {"name": "Asha", "age_band": "30-40", "region": "south"},
            {"name": "Ravi", "age_band": "30-40", "region": "south"},
            {"name": "Meera", "age_band": "50-60", "region": "north"},
        ]
    )
    pseudo = pseudonymize_columns(df, ["name"], salt="unit-salt")
    assert pseudo.loc[0, "name"] != "Asha"
    assert len(str(pseudo.loc[0, "name"])) == 16

    fail_k = check_k_anonymity(pseudo, ["age_band", "region"], k=2)
    assert fail_k.passes is False
    assert fail_k.min_group_size == 1
    assert fail_k.violating_groups_count == 1

    pass_k = check_k_anonymity(pseudo.iloc[:2], ["age_band", "region"], k=2)
    assert pass_k.passes is True
    assert pass_k.min_group_size == 2

    empty_k = check_k_anonymity(pseudo.iloc[0:0], ["age_band", "region"], k=2)
    assert empty_k.passes is False
    assert isinstance(TokenPayload(sub="u", role=Role.ANALYST, exp=9999999999), TokenPayload)
