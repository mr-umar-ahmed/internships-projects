"""Quantile demand forecasting: LightGBM Quantile Regressor and PyTorch N-BEATS."""

from __future__ import annotations

from typing import cast

import numpy as np
import torch
import torch.nn as nn
from lightgbm import LGBMRegressor
from pydantic import BaseModel

from platform_core.training import set_global_seed

QUANTILES: tuple[float, float, float] = (0.1, 0.5, 0.9)


class QuantileForecastMetrics(BaseModel):
    """Evaluation summary for p10/p50/p90 probabilistic demand forecasting."""

    model_name: str
    mean_pinball_loss: float
    p50_mae: float
    interval_80_coverage: float


def compute_pinball_loss(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    quantile: float,
) -> float:
    """Compute scalar quantile (pinball) loss for a single quantile level."""
    err = y_true - y_pred
    return float(np.mean(np.maximum(quantile * err, (quantile - 1.0) * err)))


def evaluate_quantile_forecast(
    model_name: str,
    y_true: np.ndarray,
    q10: np.ndarray,
    q50: np.ndarray,
    q90: np.ndarray,
) -> QuantileForecastMetrics:
    """Evaluate pinball loss, median MAE, and empirical [p10, p90] interval coverage."""
    yt = np.asarray(y_true, dtype=float).reshape(-1)
    p10 = np.asarray(q10, dtype=float).reshape(-1)
    p50 = np.asarray(q50, dtype=float).reshape(-1)
    p90 = np.asarray(q90, dtype=float).reshape(-1)

    losses = [
        compute_pinball_loss(yt, p10, 0.1),
        compute_pinball_loss(yt, p50, 0.5),
        compute_pinball_loss(yt, p90, 0.9),
    ]
    mae = float(np.mean(np.abs(yt - p50)))
    cov = float(np.mean((yt >= p10) & (yt <= p90)))
    return QuantileForecastMetrics(
        model_name=model_name,
        mean_pinball_loss=round(float(np.mean(losses)), 4),
        p50_mae=round(mae, 4),
        interval_80_coverage=round(cov, 4),
    )


class LightGBMQuantileForecaster:
    """Three independent LightGBM quantile regressors predicting `(p10, p50, p90)`."""

    def __init__(self, *, seed: int = 42) -> None:
        self.seed = seed
        self.models: dict[float, LGBMRegressor] = {
            q: LGBMRegressor(
                objective="quantile",
                alpha=q,
                n_estimators=100,
                num_leaves=15,
                learning_rate=0.05,
                random_state=seed,
                verbose=-1,
                n_jobs=2,
            )
            for q in QUANTILES
        }

    def fit(self, x_train: np.ndarray, y_train: np.ndarray) -> LightGBMQuantileForecaster:
        for model in self.models.values():
            model.fit(x_train, y_train)
        return self

    def predict_quantiles(self, x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        raw = np.column_stack([self.models[q].predict(x) for q in QUANTILES])
        raw = np.clip(raw, 0.0, None)
        sorted_q = np.sort(raw, axis=1)
        return sorted_q[:, 0], sorted_q[:, 1], sorted_q[:, 2]


class _NBeatsBlock(nn.Module):
    def __init__(self, in_features: int, hidden_dim: int, out_dim: int) -> None:
        super().__init__()
        self.fc = nn.Sequential(
            nn.Linear(in_features, hidden_dim),
            nn.GELU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.GELU(),
        )
        self.backcast = nn.Linear(hidden_dim, in_features)
        self.forecast = nn.Linear(hidden_dim, out_dim)

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        h = self.fc(x)
        return x - self.backcast(h), self.forecast(h)


class NBeatsQuantileNet(nn.Module):
    """Lightweight residual N-BEATS stack outputting `(p10, p50, p90)` demand quantiles."""

    def __init__(self, in_features: int, *, hidden_dim: int = 48, n_blocks: int = 3) -> None:
        super().__init__()
        self.blocks = nn.ModuleList(
            [_NBeatsBlock(in_features, hidden_dim, len(QUANTILES)) for _ in range(n_blocks)]
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        residual = x
        total_forecast = torch.zeros(x.size(0), len(QUANTILES), device=x.device)
        for block in self.blocks:
            residual, forecast = block(residual)
            total_forecast = total_forecast + forecast
        return cast(torch.Tensor, torch.nn.functional.softplus(total_forecast))


def train_nbeats_quantile(
    x_train: np.ndarray,
    y_train: np.ndarray,
    *,
    epochs: int = 40,
    lr: float = 8e-3,
    seed: int = 42,
) -> NBeatsQuantileNet:
    """Train N-BEATS quantile forecaster using summed pinball loss on CPU."""
    set_global_seed(seed)
    model = NBeatsQuantileNet(in_features=x_train.shape[1])
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    xt = torch.tensor(x_train, dtype=torch.float32)
    yt = torch.tensor(y_train, dtype=torch.float32).unsqueeze(-1)
    q_tensor = torch.tensor(QUANTILES, dtype=torch.float32).view(1, -1)

    model.train()
    for _ in range(epochs):
        optimizer.zero_grad()
        preds = model(xt)
        err = yt - preds
        loss = torch.maximum(q_tensor * err, (q_tensor - 1.0) * err).mean()
        loss.backward()
        optimizer.step()
    model.eval()
    return model


def predict_nbeats_quantiles(
    model: NBeatsQuantileNet,
    x: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Predict monotonically sorted `(p10, p50, p90)` arrays from N-BEATS."""
    model.eval()
    with torch.no_grad():
        raw = model(torch.tensor(x, dtype=torch.float32)).cpu().numpy()
    sorted_q = np.sort(np.clip(raw, 0.0, None), axis=1)
    return sorted_q[:, 0], sorted_q[:, 1], sorted_q[:, 2]
