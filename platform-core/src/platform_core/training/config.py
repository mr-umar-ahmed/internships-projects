"""Hydra and Pydantic configuration loading for reproducible training runs."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from hydra import compose, initialize_config_dir
from hydra.core.global_hydra import GlobalHydra
from omegaconf import OmegaConf
from pydantic import BaseModel, ConfigDict, Field


class TrainingConfig(BaseModel):
    """Typed training configuration shared across VitalSense and PriceMind pipelines."""

    model_config = ConfigDict(extra="allow")

    experiment_name: str = "default_experiment"
    run_name: str = "baseline_run"
    seed: int = Field(default=42, ge=0)
    mode: str = Field(default="smoke", pattern="^(smoke|full)$")
    artifact_dir: str = "artifacts"
    params: dict[str, Any] = Field(default_factory=dict)


def load_hydra_config(
    config_dir: Path,
    config_name: str = "config",
    overrides: list[str] | None = None,
) -> TrainingConfig:
    """Load a YAML config via Hydra's compose API and validate it as `TrainingConfig`."""
    resolved_dir = str(config_dir.resolve())
    GlobalHydra.instance().clear()
    try:
        with initialize_config_dir(version_base=None, config_dir=resolved_dir):
            cfg = compose(config_name=config_name, overrides=overrides or [])
            raw = OmegaConf.to_container(cfg, resolve=True)
    finally:
        GlobalHydra.instance().clear()

    if not isinstance(raw, dict):
        raise TypeError("Hydra config root must resolve to a mapping/dictionary.")
    return TrainingConfig.model_validate(raw)
