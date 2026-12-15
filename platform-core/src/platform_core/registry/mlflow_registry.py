"""MLflow tracking and Model Registry wrappers with alias promotion and rollback."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import mlflow
import mlflow.sklearn
from mlflow.tracking import MlflowClient
from pydantic import BaseModel


class RegisteredModelInfo(BaseModel):
    """Metadata returned when a model version is registered or resolved."""

    name: str
    version: str
    run_id: str
    aliases: list[str] = []


class MLflowRegistryClient:
    """Local-first MLflow tracking & model registry wrapper."""

    def __init__(self, tracking_uri: str | Path) -> None:
        if isinstance(tracking_uri, Path):
            self.tracking_uri = tracking_uri.resolve().as_uri()
        else:
            self.tracking_uri = tracking_uri
        mlflow.set_tracking_uri(self.tracking_uri)
        self._client = MlflowClient(tracking_uri=self.tracking_uri)

    def log_sklearn_run(
        self,
        *,
        experiment_name: str,
        run_name: str,
        params: dict[str, Any],
        metrics: dict[str, float],
        model: Any,
        artifact_path: str = "model",
        registered_model_name: str | None = None,
        alias: str | None = None,
        pip_requirements: list[str] | None = None,
    ) -> RegisteredModelInfo:
        """Log params/metrics/model to MLflow and optionally register + assign an alias."""
        mlflow.set_tracking_uri(self.tracking_uri)
        mlflow.set_experiment(experiment_name)
        with mlflow.start_run(run_name=run_name) as run:
            if params:
                mlflow.log_params({k: str(v) for k, v in params.items()})
            if metrics:
                mlflow.log_metrics(metrics)
            mlflow.sklearn.log_model(
                sk_model=model,
                artifact_path=artifact_path,
                registered_model_name=registered_model_name,
                pip_requirements=pip_requirements or ["scikit-learn"],
            )
            run_id = run.info.run_id

        if registered_model_name is None:
            return RegisteredModelInfo(name=run_name, version="0", run_id=run_id)

        versions = self._client.search_model_versions(f"name='{registered_model_name}'")
        matching = [v for v in versions if v.run_id == run_id]
        version_str = str(matching[0].version) if matching else str(versions[-1].version)

        aliases: list[str] = []
        if alias is not None:
            self.set_alias(registered_model_name, version_str, alias)
            aliases.append(alias)

        return RegisteredModelInfo(
            name=registered_model_name,
            version=version_str,
            run_id=run_id,
            aliases=aliases,
        )

    def set_alias(self, model_name: str, version: str, alias: str) -> None:
        """Point an alias (e.g., 'staging' or 'champion') to a registered model version."""
        self._client.set_registered_model_alias(name=model_name, alias=alias, version=version)

    def rollback_alias(self, model_name: str, alias: str, target_version: str) -> None:
        """Re-point an existing alias to a previous verified version."""
        self._client.set_registered_model_alias(
            name=model_name,
            alias=alias,
            version=target_version,
        )

    def get_version_by_alias(self, model_name: str, alias: str) -> RegisteredModelInfo:
        """Resolve registered model metadata for a given alias."""
        mv = self._client.get_model_version_by_alias(name=model_name, alias=alias)
        return RegisteredModelInfo(
            name=mv.name,
            version=str(mv.version),
            run_id=str(mv.run_id),
            aliases=list(mv.aliases),
        )

    def load_sklearn_by_alias(self, model_name: str, alias: str) -> Any:
        """Load a registered scikit-learn model by alias."""
        mlflow.set_tracking_uri(self.tracking_uri)
        return mlflow.sklearn.load_model(f"models:/{model_name}@{alias}")
