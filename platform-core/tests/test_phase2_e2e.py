"""End-to-end Phase 2 integration smoke test across platform-core modules."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient
from sklearn.linear_model import LogisticRegression

from platform_core.feature_store import DuckDBFeatureStore
from platform_core.privacy import scrub_pii_text
from platform_core.registry import MLflowRegistryClient
from platform_core.serving import (
    AuthConfig,
    Role,
    build_protected_predict_router,
    create_access_token,
    create_base_app,
)
from platform_core.training import SklearnTrainer, load_hydra_config


def test_phase2_end_to_end_pipeline(tmp_path: Path) -> None:
    # 1. Write longitudinal features to DuckDBFeatureStore and perform point-in-time join.
    fs = DuckDBFeatureStore(tmp_path / "feature_store")
    t0 = datetime(2025, 6, 1, tzinfo=UTC)
    rng = np.random.default_rng(42)

    feature_rows = []
    entity_rows = []
    for idx in range(40):
        pid = f"PAT-{idx:03d}"
        glucose = float(80.0 + idx * 3.0 + rng.normal(0, 4))
        sbp = float(110.0 + idx * 1.2 + rng.normal(0, 3))
        label = int(glucose > 135.0)
        feature_rows.append(
            {
                "patient_id": pid,
                "event_timestamp": t0,
                "glucose_mg_dl": glucose,
                "systolic_bp_mmhg": sbp,
            }
        )
        # Future observation should never leak into t0 + 1h join
        feature_rows.append(
            {
                "patient_id": pid,
                "event_timestamp": t0 + timedelta(days=5),
                "glucose_mg_dl": 999.0,
                "systolic_bp_mmhg": 250.0,
            }
        )
        entity_rows.append(
            {"patient_id": pid, "label_ts": t0 + timedelta(hours=1), "target": label}
        )

    fs.write_features(
        "patient_vitals",
        pd.DataFrame(feature_rows),
        entity_col="patient_id",
        timestamp_col="event_timestamp",
    )
    dataset = fs.get_historical_features(
        "patient_vitals",
        pd.DataFrame(entity_rows),
        entity_col="patient_id",
        entity_timestamp_col="label_ts",
        feature_cols=["glucose_mg_dl", "systolic_bp_mmhg"],
    )
    assert dataset["glucose_mg_dl"].max() < 300.0

    # 2. Load Hydra config and train deterministic baseline via SklearnTrainer.
    cfg_dir = tmp_path / "conf"
    cfg_dir.mkdir()
    (cfg_dir / "smoke.yaml").write_text(
        f"experiment_name: phase2_e2e\nrun_name: lr_smoke\nseed: 42\nmode: smoke\n"
        f"artifact_dir: {(tmp_path / 'artifacts').as_posix()}\nparams:\n  C: 1.0\n",
        encoding="utf-8",
    )
    cfg = load_hydra_config(cfg_dir, config_name="smoke")

    x = dataset[["glucose_mg_dl", "systolic_bp_mmhg"]].to_numpy()
    y = dataset["target"].to_numpy()
    trainer = SklearnTrainer(LogisticRegression(), cfg, task_type="classification")
    res = trainer.fit_and_evaluate(x[:30], y[:30], x[30:], y[30:])
    assert res.metrics["val_accuracy"] >= 0.7

    # 3. Log & register model in local MLflow, assign @champion alias, and reload.
    registry = MLflowRegistryClient(f"sqlite:///{(tmp_path / 'mlflow.db').as_posix()}")
    reg_info = registry.log_sklearn_run(
        experiment_name=cfg.experiment_name,
        run_name=cfg.run_name,
        params=cfg.params,
        metrics=res.metrics,
        model=trainer.estimator,
        registered_model_name="vitalsense_smoke",
        alias="champion",
    )
    assert reg_info.version == "1"
    loaded_model = registry.load_sklearn_by_alias("vitalsense_smoke", "champion")

    # 4. Serve loaded model via FastAPI with RBAC + PII scrubbing.
    secret = "e2e-smoke-test-jwt-secret-key-2026"  # noqa: S105
    auth_cfg = AuthConfig(secret_key=secret)
    app = create_base_app(title="e2e-serving", auth_config=auth_cfg)

    def _predict(payload: dict[str, object], claims: object) -> dict[str, object]:
        note = scrub_pii_text(str(payload.get("note", "")))
        vec = np.array([[float(payload["glucose"]), float(payload["sbp"])]])  # type: ignore[arg-type]
        prob = float(loaded_model.predict_proba(vec)[0, 1])
        return {"risk_prob": round(prob, 4), "scrubbed_note": note}

    app.include_router(
        build_protected_predict_router(
            auth_config=auth_cfg,
            allowed_roles=(Role.DOCTOR,),
            predict_fn=_predict,
        )
    )
    client = TestClient(app)
    token = create_access_token(subject="dr-rao", role=Role.DOCTOR, secret_key=secret)
    resp = client.post(
        "/predict",
        json={"glucose": 175.0, "sbp": 145.0, "note": "Reach at dr@clinic.org"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["risk_prob"] > 0.5
    assert "dr@clinic.org" not in body["scrubbed_note"]
