"""Phase 10 tests: Flower FL + Opacus DP-SGD, Fairlearn EO mitigation, and VitalSense red-team."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression

from platform_core.serving.gateway import create_platform_gateway
from vitalsense.evaluation import (
    audit_fairlearn_classifier,
    mitigate_equalized_odds,
    run_vitalsense_redteam_suite,
)
from vitalsense.federated import (
    compare_centralized_vs_federated,
    partition_non_iid_hospitals,
)


def test_non_iid_hospital_partitioning_and_flower_dp_comparison() -> None:
    x, y = make_classification(
        n_samples=340,
        n_features=8,
        n_informative=5,
        random_state=17,
    )
    x = x.astype(np.float32)
    y = y.astype(np.int64)
    x_tr, y_tr = x[:260], y[:260]
    x_te, y_te = x[260:], y[260:]

    parts = partition_non_iid_hospitals(x_tr, y_tr, num_hospitals=4, dirichlet_alpha=0.5, seed=17)
    assert len(parts) == 4
    rates = [p.positive_rate for p in parts]
    assert max(rates) > min(rates)  # Genuinely non-IID prevalence across hospitals

    with pytest.raises(ValueError):
        partition_non_iid_hospitals(x_tr, y_tr, num_hospitals=2)

    report = compare_centralized_vs_federated(
        x_tr,
        y_tr,
        x_te,
        y_te,
        num_hospitals=4,
        num_rounds=3,
        noise_multiplier=1.2,
        seed=17,
    )
    assert report.centralized_roc_auc > 0.65
    assert report.fedavg_nondp.num_hospitals == 4
    assert len(report.fedavg_nondp.round_history) == 3
    assert report.fedavg_dp.dp_enabled is True
    assert report.fedavg_dp.max_client_epsilon is not None
    assert report.fedavg_dp.max_client_epsilon > 0.0
    assert (
        report.fedavg_dp.round_history[-1].max_client_epsilon == report.fedavg_dp.max_client_epsilon
    )


def test_fairlearn_equalized_odds_audit_and_mitigation() -> None:
    rng = np.random.default_rng(123)
    n = 500
    sens = rng.choice(["urban", "rural"], size=n, p=[0.6, 0.4])
    x1 = rng.normal(0.0, 1.0, size=n)
    # Introduce systemic group threshold bias on feature 1
    x2 = rng.normal(0.0, 1.0, size=n) + np.where(sens == "rural", -1.4, 0.8)
    logits = 1.6 * x1 + 0.9 * (x2 - np.where(sens == "rural", -1.4, 0.8))
    probs_true = 1.0 / (1.0 + np.exp(-logits))
    y = (rng.random(n) < probs_true).astype(int)
    x = np.column_stack([x1, x2])

    x_tr, y_tr, s_tr = x[:320], y[:320], sens[:320]
    x_te, y_te, s_te = x[320:], y[320:], sens[320:]

    clf = LogisticRegression(random_state=123)
    mitigation = mitigate_equalized_odds(
        clf,
        x_tr,
        y_tr,
        s_tr,
        x_te,
        y_te,
        s_te,
        attribute_name="region",
        max_eo_gap=0.20,
        seed=123,
    )
    assert mitigation.before.attribute_name == "region"
    assert mitigation.after.equalized_odds_difference <= mitigation.before.equalized_odds_difference
    assert mitigation.equalized_odds_reduction >= 0.0

    direct = audit_fairlearn_classifier(
        y_te, clf.predict_proba(x_te)[:, 1], s_te, attribute_name="region"
    )
    assert set(direct.tpr_by_group.keys()) == {"rural", "urban"}


def test_vitalsense_redteam_suite_against_gateway(tmp_path: Path) -> None:
    db_file = tmp_path / "rt.db"
    app = create_platform_gateway(database_url=f"sqlite:///{db_file.as_posix()}")
    client = TestClient(app)
    token_resp = client.post(
        "/api/v1/auth/demo-token",
        json={"username": "rt_doctor", "role": "doctor"},
    )
    assert token_resp.status_code == 200
    token = token_resp.json()["access_token"]
    report = run_vitalsense_redteam_suite(
        client=client,
        auth_headers={"Authorization": f"Bearer {token}"},
    )
    assert report.total_cases >= 10
    assert report.failed_cases == 0
    assert report.all_passed is True
