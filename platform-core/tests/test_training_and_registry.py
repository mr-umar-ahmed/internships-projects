"""Tests for training harness, Hydra config loading, seeding, and MLflow registry."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression, Ridge

from platform_core.registry import MLflowRegistryClient
from platform_core.training import (
    EarlyStoppingCallback,
    HistoryCallback,
    SklearnTrainer,
    TrainingConfig,
    load_hydra_config,
    set_global_seed,
)


def test_set_global_seed_reproducible() -> None:
    set_global_seed(123)
    draw_a = np.random.rand(5)
    set_global_seed(123)
    draw_b = np.random.rand(5)
    assert np.allclose(draw_a, draw_b)


def test_load_hydra_config_with_overrides(tmp_path: Path) -> None:
    cfg_file = tmp_path / "train.yaml"
    cfg_file.write_text(
        "experiment_name: vitalsense_exp\n"
        "run_name: lr_baseline\n"
        "seed: 42\n"
        "mode: smoke\n"
        "params:\n"
        "  C: 1.0\n",
        encoding="utf-8",
    )
    cfg = load_hydra_config(tmp_path, config_name="train", overrides=["seed=99", "params.C=0.5"])
    assert cfg.experiment_name == "vitalsense_exp"
    assert cfg.seed == 99
    assert cfg.params["C"] == 0.5


def test_early_stopping_and_history_callbacks() -> None:
    early = EarlyStoppingCallback(monitor="val_loss", patience=2, mode="min")
    history = HistoryCallback()

    assert history.on_epoch_end(0, {"val_loss": 0.5}) is True
    assert early.on_epoch_end(0, {"val_loss": 0.5}) is True
    assert early.on_epoch_end(1, {"val_loss": 0.6}) is True
    assert early.on_epoch_end(2, {"val_loss": 0.7}) is False
    assert early.stopped_early is True
    assert len(history.history) == 1


def test_sklearn_trainer_classification_and_regression(tmp_path: Path) -> None:
    rng = np.random.default_rng(7)
    x = rng.normal(size=(60, 4))
    y_cls = (x[:, 0] + x[:, 1] > 0).astype(int)
    y_reg = 2.5 * x[:, 0] - 1.2 * x[:, 1]

    cls_cfg = TrainingConfig(
        experiment_name="cls_exp",
        run_name="lr_cls",
        seed=7,
        artifact_dir=str(tmp_path),
    )
    cls_trainer = SklearnTrainer(LogisticRegression(), cls_cfg, task_type="classification")
    cls_res = cls_trainer.fit_and_evaluate(x[:40], y_cls[:40], x[40:], y_cls[40:])
    assert Path(cls_res.artifact_path).exists()
    assert "val_accuracy" in cls_res.metrics
    assert "val_roc_auc" in cls_res.metrics

    reg_cfg = TrainingConfig(
        experiment_name="reg_exp",
        run_name="ridge_reg",
        seed=7,
        artifact_dir=str(tmp_path),
    )
    reg_trainer = SklearnTrainer(Ridge(), reg_cfg, task_type="regression")
    reg_res = reg_trainer.fit_and_evaluate(x[:40], y_reg[:40], x[40:], y_reg[40:])
    assert "val_rmse" in reg_res.metrics

    with pytest.raises(ValueError, match="task_type"):
        SklearnTrainer(Ridge(), reg_cfg, task_type="clustering")


def test_mlflow_registry_register_alias_and_rollback(tmp_path: Path) -> None:
    tracking_db = tmp_path / "mlflow.db"
    client = MLflowRegistryClient(f"sqlite:///{tracking_db.as_posix()}")

    x = np.array([[0.0, 0.0], [1.0, 1.0], [2.0, 2.0], [3.0, 3.0]])
    y = np.array([0, 0, 1, 1])
    model_v1 = LogisticRegression(C=1.0).fit(x, y)
    model_v2 = LogisticRegression(C=0.2).fit(x, y)

    info_v1 = client.log_sklearn_run(
        experiment_name="registry_test",
        run_name="run_v1",
        params={"C": 1.0},
        metrics={"val_accuracy": 0.90},
        model=model_v1,
        registered_model_name="demo_classifier",
        alias="champion",
    )
    assert info_v1.version == "1"
    assert client.get_version_by_alias("demo_classifier", "champion").version == "1"

    info_v2 = client.log_sklearn_run(
        experiment_name="registry_test",
        run_name="run_v2",
        params={"C": 0.2},
        metrics={"val_accuracy": 0.85},
        model=model_v2,
        registered_model_name="demo_classifier",
        alias="staging",
    )
    assert info_v2.version == "2"

    client.set_alias("demo_classifier", info_v2.version, "champion")
    assert client.get_version_by_alias("demo_classifier", "champion").version == "2"

    client.rollback_alias("demo_classifier", "champion", info_v1.version)
    assert client.get_version_by_alias("demo_classifier", "champion").version == "1"

    loaded = client.load_sklearn_by_alias("demo_classifier", "champion")
    preds = loaded.predict(x)
    assert len(preds) == 4
