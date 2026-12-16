"""Time-to-event survival modeling: Cox linear baseline & PyTorch DeepSurv."""

from __future__ import annotations

import os
from typing import Any, cast

import numpy as np
import torch
import torch.nn as nn
from numpy.typing import ArrayLike
from pydantic import BaseModel

from platform_core.training import set_global_seed


class SurvivalEvaluationResult(BaseModel):
    """Summary metrics for a survival / time-to-event run."""

    model_name: str
    train_c_index: float
    test_c_index: float
    event_rate_test: float


class LinearCoxBaseline(nn.Module):
    """Linear proportional hazards log-risk baseline trained via Cox partial likelihood."""

    def __init__(self, in_features: int) -> None:
        super().__init__()
        self.linear = nn.Linear(in_features, 1, bias=False)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return cast(torch.Tensor, self.linear(x).squeeze(-1))


class DeepSurvNet(nn.Module):
    """Non-linear PyTorch DeepSurv network estimating log-risk hazard h(x)."""

    def __init__(
        self,
        in_features: int,
        *,
        hidden_dim: int = 32,
        dropout: float = 0.15,
    ) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_features, hidden_dim),
            nn.SELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.SELU(),
            nn.Linear(hidden_dim // 2, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return cast(torch.Tensor, self.net(x).squeeze(-1))


def cox_partial_likelihood_loss(
    log_hazards: torch.Tensor,
    durations: torch.Tensor,
    events: torch.Tensor,
) -> torch.Tensor:
    """Compute negative Cox partial log-likelihood loss over observed events.

    Args:
        log_hazards: Predicted log-risk scores ``h(x)`` of shape ``(batch,)``.
        durations: Observed survival/censoring times ``T_i > 0`` of shape ``(batch,)``.
        events: Binary event indicators ``E_i in {0, 1}`` of shape ``(batch,)``.

    Returns:
        Scalar negative partial log-likelihood normalized by number of observed events.
    """
    # TODO(umar): Implement negative Cox partial log-likelihood loss!
    # Formula:
    #   Sort samples by descending duration T_i so risk set R(T_i) = {j : T_j >= T_i}
    #   becomes a prefix sum (`torch.logcumsumexp`) over the sorted log_hazards!
    #   L = - mean_{i : E_i == 1} ( h_i - log( sum_{j in R(T_i)} exp(h_j) ) )
    # Set USE_REFERENCE_LOSSES=0 when testing your own Cox loss implementation.
    if os.getenv("USE_REFERENCE_LOSSES", "1") == "1":
        n_events = torch.clamp(events.sum(), min=1.0)
        order = torch.argsort(durations, descending=True)
        sorted_h = torch.clamp(log_hazards[order], min=-15.0, max=15.0)
        sorted_e = events[order]
        log_risk_set = torch.logcumsumexp(sorted_h, dim=0)
        uncensored_ll = (sorted_h - log_risk_set) * sorted_e
        return -uncensored_ll.sum() / n_events
    raise NotImplementedError(
        "Custom Cox partial likelihood loss not implemented; fill in TODO(umar) or set USE_REFERENCE_LOSSES=1"
    )


def concordance_index(
    durations: ArrayLike,
    events: ArrayLike,
    risk_scores: ArrayLike,
) -> float:
    """Compute Harrell's C-index (fraction of concordant comparable pairs)."""
    t = np.asarray(durations, dtype=float).reshape(-1)
    e = np.asarray(events, dtype=int).reshape(-1)
    r = np.asarray(risk_scores, dtype=float).reshape(-1)

    concordant = 0.0
    permissible = 0.0
    n = len(t)
    for i in range(n):
        if e[i] != 1:
            continue
        for j in range(n):
            if i == j or t[j] <= t[i]:
                continue
            permissible += 1.0
            if r[i] > r[j]:
                concordant += 1.0
            elif r[i] == r[j]:
                concordant += 0.5
    if permissible == 0.0:
        return 0.5
    return round(float(concordant / permissible), 4)


def train_survival_model(
    model: nn.Module,
    x_train: np.ndarray,
    d_train: np.ndarray,
    e_train: np.ndarray,
    x_test: np.ndarray,
    d_test: np.ndarray,
    e_test: np.ndarray,
    *,
    model_name: str,
    epochs: int = 30,
    lr: float = 0.02,
    weight_decay: float = 1e-3,
    seed: int = 42,
) -> tuple[SurvivalEvaluationResult, Any]:
    """Fit a PyTorch survival model on CPU and evaluate Harrell's C-index."""
    set_global_seed(seed)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=weight_decay)

    xt = torch.tensor(x_train, dtype=torch.float32)
    dt = torch.tensor(d_train, dtype=torch.float32)
    et = torch.tensor(e_train, dtype=torch.float32)
    x_te = torch.tensor(x_test, dtype=torch.float32)

    model.train()
    for _ in range(epochs):
        optimizer.zero_grad()
        loss = cox_partial_likelihood_loss(model(xt), dt, et)
        loss.backward()
        optimizer.step()

    model.eval()
    with torch.no_grad():
        train_risk = model(xt).numpy()
        test_risk = model(x_te).numpy()

    return (
        SurvivalEvaluationResult(
            model_name=model_name,
            train_c_index=concordance_index(d_train, e_train, train_risk),
            test_c_index=concordance_index(d_test, e_test, test_risk),
            event_rate_test=round(float(np.mean(e_test)), 4),
        ),
        model,
    )
