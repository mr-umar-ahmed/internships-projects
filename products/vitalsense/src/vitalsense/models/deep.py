"""Deep multi-task models: FT-Transformer (tabular) + 1D-CNN-GRU (vitals time series)."""

from __future__ import annotations

import os
from typing import cast

import torch
import torch.nn as nn
import torch.nn.functional as F  # noqa: N812

MULTITASK_TARGETS: tuple[str, ...] = ("diabetes", "hypertension", "cvd", "ckd")


class FTTransformerEncoder(nn.Module):
    """Feature-Tokenizer Transformer encoder for tabular clinical features."""

    def __init__(
        self,
        num_features: int,
        *,
        d_token: int = 32,
        n_heads: int = 4,
        n_layers: int = 2,
        dropout: float = 0.15,
    ) -> None:
        super().__init__()
        self.num_features = num_features
        self.feature_weights = nn.Parameter(torch.randn(num_features, d_token) * 0.05)
        self.feature_biases = nn.Parameter(torch.zeros(num_features, d_token))
        self.cls_token = nn.Parameter(torch.randn(1, 1, d_token) * 0.05)

        encoder_layer = nn.TransformerEncoderLayer(
            d_model=d_token,
            nhead=n_heads,
            dim_feedforward=d_token * 2,
            dropout=dropout,
            activation="gelu",
            batch_first=True,
        )
        self.transformer = nn.TransformerEncoder(encoder_layer, num_layers=n_layers)
        self.norm = nn.LayerNorm(d_token)

    def forward(self, x_tab: torch.Tensor) -> torch.Tensor:
        """Encode `(batch, num_features)` into `(batch, d_token)` CLS representation."""
        tokens = x_tab.unsqueeze(-1) * self.feature_weights.unsqueeze(
            0
        ) + self.feature_biases.unsqueeze(0)
        cls_tokens = self.cls_token.expand(x_tab.size(0), -1, -1)
        seq = torch.cat([cls_tokens, tokens], dim=1)
        encoded = self.transformer(seq)
        return cast(torch.Tensor, self.norm(encoded[:, 0, :]))


class VitalsSequenceEncoder(nn.Module):
    """1D-CNN + GRU encoder over masked longitudinal vitals `(batch, seq_len, channels)`."""

    def __init__(
        self,
        in_channels: int,
        *,
        d_model: int = 32,
        dropout: float = 0.15,
    ) -> None:
        super().__init__()
        self.conv1d = nn.Conv1d(in_channels, d_model, kernel_size=3, padding=1)
        self.dropout = nn.Dropout(dropout)
        self.gru = nn.GRU(d_model, d_model, num_layers=1, batch_first=True)
        self.norm = nn.LayerNorm(d_model)

    def forward(self, x_seq: torch.Tensor) -> torch.Tensor:
        """Encode `(batch, seq_len, in_channels)` into `(batch, d_model)` sequence summary."""
        conv_in = x_seq.transpose(1, 2)
        conv_out = F.gelu(self.conv1d(conv_in)).transpose(1, 2)
        conv_out = self.dropout(conv_out)
        gru_out, _ = self.gru(conv_out)
        pooled = gru_out.mean(dim=1)
        return cast(torch.Tensor, self.norm(pooled))


class MultiTaskRiskNet(nn.Module):
    """Joint multi-modal risk predictor for Diabetes, Hypertension, CVD, and CKD."""

    def __init__(
        self,
        num_tab_features: int,
        num_seq_channels: int,
        *,
        num_tasks: int = 4,
        d_model: int = 32,
        dropout: float = 0.2,
    ) -> None:
        super().__init__()
        self.tab_encoder = FTTransformerEncoder(
            num_tab_features,
            d_token=d_model,
            dropout=dropout,
        )
        self.seq_encoder = VitalsSequenceEncoder(
            num_seq_channels,
            d_model=d_model,
            dropout=dropout,
        )
        self.fusion = nn.Sequential(
            nn.Linear(d_model * 2, d_model),
            nn.GELU(),
            nn.Dropout(dropout),
        )
        self.task_log_vars = nn.Parameter(torch.zeros(num_tasks))
        self.head = nn.Linear(d_model, num_tasks)

    def forward(self, x_tab: torch.Tensor, x_seq: torch.Tensor) -> torch.Tensor:
        """Return raw multi-task logits of shape `(batch, num_tasks)`."""
        tab_emb = self.tab_encoder(x_tab)
        seq_emb = self.seq_encoder(x_seq)
        fused = self.fusion(torch.cat([tab_emb, seq_emb], dim=-1))
        return cast(torch.Tensor, self.head(fused))


def compute_multitask_loss(
    logits: torch.Tensor,
    targets: torch.Tensor,
    log_vars: torch.Tensor | None = None,
) -> torch.Tensor:
    """Compute joint multi-task BCE loss across Diabetes, Hypertension, CVD, and CKD.

    Args:
        logits: Model output logits of shape ``(batch, num_tasks)``.
        targets: Binary labels in ``{0, 1}`` of shape ``(batch, num_tasks)``.
        log_vars: Optional learnable homoscedastic log-variance parameters ``s_i = log(sigma_i^2)``
            of shape ``(num_tasks,)`` for Kendall et al. (2018) task weighting.

    Returns:
        Scalar PyTorch loss tensor suitable for ``loss.backward()``.
    """
    # TODO(umar): Implement your multi-task loss weighting here!
    # Suggested designs to experiment with:
    #   1. Homoscedastic uncertainty weighting (Kendall et al.):
    #        per_task_bce = F.binary_cross_entropy_with_logits(logits, targets, reduction="none").mean(dim=0)
    #        precision = torch.exp(-log_vars)
    #        loss = torch.sum(precision * per_task_bce + 0.5 * log_vars)
    #   2. Class-imbalance-aware Focal BCE for rarer outcomes (CVD / CKD):
    #        p = torch.sigmoid(logits)
    #        pt = targets * p + (1 - targets) * (1 - p)
    #        focal_weight = (1 - pt) ** gamma
    # Set USE_REFERENCE_LOSSES=0 when benchmarking your custom loss implementation.
    if os.getenv("USE_REFERENCE_LOSSES", "1") == "1":
        per_task = F.binary_cross_entropy_with_logits(logits, targets, reduction="none").mean(dim=0)
        if log_vars is not None:
            clamped = torch.clamp(log_vars, min=-4.0, max=4.0)
            return torch.sum(0.5 * torch.exp(-clamped) * per_task + 0.5 * clamped)
        return per_task.mean()
    raise NotImplementedError(
        "Custom multi-task loss not implemented; fill in TODO(umar) or set USE_REFERENCE_LOSSES=1"
    )
