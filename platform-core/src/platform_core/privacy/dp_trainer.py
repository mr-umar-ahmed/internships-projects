"""Differential-privacy PyTorch trainer powered by Opacus RDP accounting."""

from __future__ import annotations

import math
import os
from typing import Any, cast

import numpy as np
import torch
import torch.nn as nn
from numpy.typing import NDArray
from opacus import PrivacyEngine
from opacus.validators import ModuleValidator
from pydantic import BaseModel
from sklearn.metrics import accuracy_score, brier_score_loss, roc_auc_score
from torch.utils.data import DataLoader, TensorDataset


class DPTrainingConfig(BaseModel):
    """Hyperparameters and privacy parameters for Opacus DP-SGD training."""

    epochs: int = 4
    batch_size: int = 32
    learning_rate: float = 0.05
    noise_multiplier: float = 1.1
    max_grad_norm: float = 1.0
    delta: float = 1e-5
    seed: int = 42


class DPTrainingResult(BaseModel):
    """Metrics and audited Rényi-DP privacy budget returned after training."""

    dp_enabled: bool
    final_loss: float
    accuracy: float
    roc_auc: float
    brier_score: float
    epsilon: float | None
    delta: float | None
    noise_multiplier: float | None
    max_grad_norm: float | None
    steps_taken: int
    privacy_note: str


class DPClinicalRiskNet(nn.Module):
    """Opacus-compatible binary clinical risk network (no BatchNorm/RNN hooks)."""

    def __init__(self, in_features: int, *, hidden_dim: int = 32) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_features, hidden_dim),
            nn.GELU(),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.GELU(),
            nn.Linear(hidden_dim // 2, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Compute risk logits of shape `(batch,)`."""
        return cast(torch.Tensor, self.net(x).squeeze(-1))


def extract_model_ndarrays(model: nn.Module) -> list[NDArray[np.float32]]:
    """Extract parameter tensors cleanly from either plain or Opacus-wrapped modules."""
    target = getattr(model, "_module", model)
    return [param.detach().cpu().numpy().astype(np.float32) for param in target.parameters()]


def load_model_ndarrays(model: nn.Module, arrays: list[NDArray[np.float32]]) -> None:
    """Copy parameter arrays in-place into either plain or Opacus-wrapped modules."""
    target = getattr(model, "_module", model)
    params = list(target.parameters())
    if len(params) != len(arrays):
        raise ValueError(f"Expected {len(params)} parameter arrays, got {len(arrays)}")
    with torch.no_grad():
        for param, arr in zip(params, arrays, strict=True):
            param.copy_(torch.as_tensor(arr, dtype=param.dtype, device=param.device))


def _evaluate_binary_classifier(
    model: nn.Module,
    x_test: NDArray[np.float32],
    y_test: NDArray[np.int64],
) -> tuple[float, float, float]:
    target = getattr(model, "_module", model)
    target.eval()
    with torch.no_grad():
        logits = target(torch.from_numpy(x_test))
        probs = torch.sigmoid(logits).cpu().numpy()
    preds = (probs >= 0.5).astype(int)
    acc = float(accuracy_score(y_test, preds))
    auc = float(roc_auc_score(y_test, probs)) if len(np.unique(y_test)) == 2 else 0.5
    brier = float(brier_score_loss(y_test, np.clip(probs, 0.0, 1.0)))
    return round(acc, 4), round(auc, 4), round(brier, 4)


def train_dp_sgd_classifier(
    x_train: NDArray[np.float32],
    y_train: NDArray[np.int64],
    x_test: NDArray[np.float32],
    y_test: NDArray[np.int64],
    *,
    config: DPTrainingConfig | None = None,
    dp_enabled: bool = True,
) -> tuple[DPClinicalRiskNet, DPTrainingResult]:
    """Train a binary classifier centrally with optional Opacus DP-SGD guarantees."""
    cfg = config or DPTrainingConfig()
    torch.manual_seed(cfg.seed)
    np.random.seed(cfg.seed)

    # TODO(umar): Tune clipping (`max_grad_norm`), `noise_multiplier`, and LR schedule
    # for optimal privacy-utility tradeoff on the full cohort.
    # Set USE_REFERENCE_DP_CONFIG=0 when supplying custom scheduler/clipping logic.
    noise_mult = cfg.noise_multiplier
    clip_norm = cfg.max_grad_norm
    if os.getenv("USE_REFERENCE_DP_CONFIG", "1") != "1":
        noise_mult = max(0.5, float(noise_mult))

    raw_model = DPClinicalRiskNet(int(x_train.shape[1]))
    if not ModuleValidator.is_valid(raw_model):
        raw_model = cast(DPClinicalRiskNet, ModuleValidator.fix(raw_model))

    ds = TensorDataset(
        torch.from_numpy(x_train.astype(np.float32)),
        torch.from_numpy(y_train.astype(np.float32)),
    )
    batch_size = min(cfg.batch_size, max(8, len(ds) // 2))
    loader: DataLoader[tuple[torch.Tensor, ...]] = DataLoader(
        ds,
        batch_size=batch_size,
        shuffle=True,
    )
    optimizer = torch.optim.SGD(raw_model.parameters(), lr=cfg.learning_rate, momentum=0.9)
    criterion = nn.BCEWithLogitsLoss()

    privacy_engine: PrivacyEngine | None = None
    active_model: nn.Module = raw_model
    active_optimizer: Any = optimizer
    active_loader: Any = loader

    if dp_enabled:
        privacy_engine = PrivacyEngine(accountant="rdp")
        active_model, active_optimizer, active_loader = privacy_engine.make_private(
            module=raw_model,
            optimizer=optimizer,
            data_loader=loader,
            noise_multiplier=noise_mult,
            max_grad_norm=clip_norm,
        )

    steps = 0
    last_loss = 0.0
    active_model.train()
    for _ in range(cfg.epochs):
        epoch_loss = 0.0
        batches = 0
        for xb, yb in active_loader:
            if xb.size(0) == 0:
                continue
            active_optimizer.zero_grad()
            logits = active_model(xb)
            loss = criterion(logits, yb)
            loss.backward()
            active_optimizer.step()
            epoch_loss += float(loss.item())
            batches += 1
            steps += 1
        last_loss = epoch_loss / max(1, batches)

    acc, auc, brier = _evaluate_binary_classifier(active_model, x_test, y_test)
    epsilon: float | None = None
    if privacy_engine is not None and steps > 0:
        eps_val = float(privacy_engine.get_epsilon(delta=cfg.delta))
        epsilon = round(eps_val, 4) if math.isfinite(eps_val) else None

    note = (
        f"Audited via Opacus RDP accountant (epsilon={epsilon}, delta={cfg.delta})."
        if dp_enabled
        else "Non-private SGD baseline (epsilon=inf; no formal DP guarantee)."
    )
    return raw_model, DPTrainingResult(
        dp_enabled=dp_enabled,
        final_loss=round(last_loss, 4),
        accuracy=acc,
        roc_auc=auc,
        brier_score=brier,
        epsilon=epsilon,
        delta=cfg.delta if dp_enabled else None,
        noise_multiplier=noise_mult if dp_enabled else None,
        max_grad_norm=clip_norm if dp_enabled else None,
        steps_taken=steps,
        privacy_note=note,
    )


def train_centralized_torch_baseline(
    x_train: NDArray[np.float32],
    y_train: NDArray[np.int64],
    x_test: NDArray[np.float32],
    y_test: NDArray[np.int64],
    *,
    config: DPTrainingConfig | None = None,
) -> tuple[DPClinicalRiskNet, DPTrainingResult]:
    """Convenience wrapper training the non-private centralized comparison baseline."""
    return train_dp_sgd_classifier(
        x_train,
        y_train,
        x_test,
        y_test,
        config=config,
        dp_enabled=False,
    )
