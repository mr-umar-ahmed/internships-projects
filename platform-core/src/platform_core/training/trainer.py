"""Common trainer abstraction, callback hooks, and scikit-learn runner."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol

import joblib
import numpy as np
from pydantic import BaseModel, Field
from sklearn.metrics import accuracy_score, f1_score, mean_squared_error, roc_auc_score

from platform_core.training.config import TrainingConfig
from platform_core.training.seeding import set_global_seed


class EstimatorProtocol(Protocol):
    """Minimal scikit-learn-compatible estimator interface."""

    def fit(self, X: Any, y: Any) -> Any:  # noqa: N803
        ...

    def predict(self, X: Any) -> Any:  # noqa: N803
        ...


class TrainerCallback:
    """Base callback with lifecycle hooks for iterative trainers."""

    def on_train_begin(self, config: TrainingConfig) -> None:
        """Called once before training starts."""

    def on_epoch_end(self, epoch: int, metrics: dict[str, float]) -> bool:
        """Called after an epoch; return False to trigger early stopping."""
        return True

    def on_train_end(self, result: TrainingResult) -> None:
        """Called after training finishes and artifacts are saved."""


class EarlyStoppingCallback(TrainerCallback):
    """Stop training when a monitored metric stops improving."""

    def __init__(self, monitor: str = "val_loss", patience: int = 3, mode: str = "min") -> None:
        self.monitor = monitor
        self.patience = patience
        self.mode = mode
        self.best_value: float | None = None
        self.wait_count = 0
        self.stopped_early = False

    def on_epoch_end(self, epoch: int, metrics: dict[str, float]) -> bool:
        if self.monitor not in metrics:
            return True
        current = metrics[self.monitor]
        improved = (
            self.best_value is None
            or (self.mode == "min" and current < self.best_value)
            or (self.mode == "max" and current > self.best_value)
        )
        if improved:
            self.best_value = current
            self.wait_count = 0
            return True
        self.wait_count += 1
        if self.wait_count >= self.patience:
            self.stopped_early = True
            return False
        return True


class HistoryCallback(TrainerCallback):
    """Record per-epoch metric history in memory."""

    def __init__(self) -> None:
        self.history: list[dict[str, float]] = []

    def on_epoch_end(self, epoch: int, metrics: dict[str, float]) -> bool:
        self.history.append({"epoch": float(epoch), **metrics})
        return True


class TrainingResult(BaseModel):
    """Serializable summary returned by a completed training run."""

    experiment_name: str
    run_name: str
    seed: int
    task_type: str
    params: dict[str, Any] = Field(default_factory=dict)
    metrics: dict[str, float] = Field(default_factory=dict)
    artifact_path: str


class SklearnTrainer:
    """Deterministic trainer for tabular classification and regression baselines."""

    def __init__(
        self,
        estimator: EstimatorProtocol,
        config: TrainingConfig,
        *,
        task_type: str = "classification",
        callbacks: list[TrainerCallback] | None = None,
    ) -> None:
        if task_type not in {"classification", "regression"}:
            raise ValueError("task_type must be 'classification' or 'regression'")
        self.estimator = estimator
        self.config = config
        self.task_type = task_type
        self.callbacks = callbacks or []

    def fit_and_evaluate(
        self,
        x_train: Any,
        y_train: Any,
        x_val: Any,
        y_val: Any,
        *,
        output_dir: Path | None = None,
    ) -> TrainingResult:
        """Seed RNGs, fit estimator, evaluate validation metrics, and persist artifact."""
        set_global_seed(self.config.seed)
        for cb in self.callbacks:
            cb.on_train_begin(self.config)

        self.estimator.fit(x_train, y_train)
        preds = np.asarray(self.estimator.predict(x_val))
        y_true = np.asarray(y_val)

        metrics: dict[str, float] = {}
        if self.task_type == "classification":
            metrics["val_accuracy"] = float(accuracy_score(y_true, preds))
            metrics["val_f1"] = float(f1_score(y_true, preds, zero_division=0))
            if hasattr(self.estimator, "predict_proba") and len(np.unique(y_true)) == 2:
                probs = np.asarray(self.estimator.predict_proba(x_val))[:, 1]
                metrics["val_roc_auc"] = float(roc_auc_score(y_true, probs))
        else:
            rmse = float(np.sqrt(mean_squared_error(y_true, preds)))
            metrics["val_rmse"] = rmse

        for cb in self.callbacks:
            cb.on_epoch_end(0, metrics)

        save_root = output_dir or Path(self.config.artifact_dir)
        save_root.mkdir(parents=True, exist_ok=True)
        model_file = save_root / f"{self.config.run_name}.joblib"
        joblib.dump(self.estimator, model_file)

        result = TrainingResult(
            experiment_name=self.config.experiment_name,
            run_name=self.config.run_name,
            seed=self.config.seed,
            task_type=self.task_type,
            params=self.config.params,
            metrics=metrics,
            artifact_path=str(model_file),
        )
        for cb in self.callbacks:
            cb.on_train_end(result)
        return result
