"""Flower non-IID multi-hospital federated learning simulation with Opacus DP-SGD."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

import flwr as fl
import numpy as np
import torch
import torch.nn as nn
from flwr.common import (
    Code,
    DisconnectRes,
    EvaluateIns,
    EvaluateRes,
    FitIns,
    FitRes,
    GetParametersIns,
    GetParametersRes,
    GetPropertiesIns,
    GetPropertiesRes,
    Parameters,
    ReconnectIns,
    Status,
    ndarrays_to_parameters,
    parameters_to_ndarrays,
)
from flwr.server.client_proxy import ClientProxy
from flwr.server.strategy import FedAvg
from numpy.typing import NDArray
from opacus import PrivacyEngine
from pydantic import BaseModel
from sklearn.metrics import accuracy_score, brier_score_loss, roc_auc_score
from torch.utils.data import DataLoader, TensorDataset

from platform_core.privacy import (
    DPClinicalRiskNet,
    DPTrainingConfig,
    extract_model_ndarrays,
    load_model_ndarrays,
    train_centralized_torch_baseline,
)

HOSPITAL_NAMES: tuple[str, ...] = (
    "hospital_mumbai_urban",
    "hospital_bengaluru_tech",
    "hospital_jaipur_rural",
    "hospital_kochi_coastal",
    "hospital_lucknow_north",
)


@dataclass(frozen=True)
class HospitalPartition:
    """Local non-IID clinical dataset held by one hospital client."""

    hospital_id: str
    x_train: NDArray[np.float32]
    y_train: NDArray[np.int64]
    x_val: NDArray[np.float32]
    y_val: NDArray[np.int64]
    positive_rate: float


class RoundMetrics(BaseModel):
    """Server-side global evaluation snapshot after one Flower communication round."""

    round_num: int
    global_accuracy: float
    global_roc_auc: float
    global_brier: float
    max_client_epsilon: float | None = None


class FederatedRunSummary(BaseModel):
    """End-to-end metrics and privacy accounting summary for one FL experiment."""

    strategy: str
    dp_enabled: bool
    num_hospitals: int
    num_rounds: int
    hospital_positive_rates: dict[str, float]
    final_accuracy: float
    final_roc_auc: float
    final_brier: float
    max_client_epsilon: float | None
    client_epsilons: dict[str, float]
    delta: float | None
    round_history: list[RoundMetrics]


class FederatedBenchmarkReport(BaseModel):
    """Side-by-side comparison: Centralized vs FedAvg vs FedAvg + Opacus DP-SGD."""

    centralized_accuracy: float
    centralized_roc_auc: float
    centralized_brier: float
    fedavg_nondp: FederatedRunSummary
    fedavg_dp: FederatedRunSummary
    utility_auc_delta_dp_vs_centralized: float
    privacy_summary: str


class _InProcessClientProxy(ClientProxy):
    """Lightweight ClientProxy adapter for synchronous Flower FedAvg strategy aggregation."""

    def __init__(self, cid: str) -> None:
        super().__init__(cid)

    def get_properties(
        self, ins: GetPropertiesIns, timeout: float | None, group_id: int | None
    ) -> GetPropertiesRes:
        return GetPropertiesRes(status=Status(code=Code.OK, message="ok"), properties={})

    def get_parameters(
        self, ins: GetParametersIns, timeout: float | None, group_id: int | None
    ) -> GetParametersRes:
        return GetParametersRes(
            status=Status(code=Code.OK, message="ok"),
            parameters=ndarrays_to_parameters([]),
        )

    def fit(self, ins: FitIns, timeout: float | None, group_id: int | None) -> FitRes:
        return FitRes(
            status=Status(code=Code.OK, message="ok"),
            parameters=ndarrays_to_parameters([]),
            num_examples=0,
            metrics={},
        )

    def evaluate(
        self, ins: EvaluateIns, timeout: float | None, group_id: int | None
    ) -> EvaluateRes:
        return EvaluateRes(
            status=Status(code=Code.OK, message="ok"),
            loss=0.0,
            num_examples=0,
            metrics={},
        )

    def reconnect(
        self, ins: ReconnectIns, timeout: float | None, group_id: int | None
    ) -> DisconnectRes:
        return DisconnectRes(reason="")


def partition_non_iid_hospitals(
    x: NDArray[np.float32],
    y: NDArray[np.int64],
    *,
    num_hospitals: int = 4,
    dirichlet_alpha: float = 0.6,
    val_fraction: float = 0.2,
    seed: int = 42,
) -> list[HospitalPartition]:
    """Split a dataset across 3-5 hospitals with Dirichlet class skew (non-IID)."""
    if not 3 <= num_hospitals <= 5:
        raise ValueError("num_hospitals must be between 3 and 5")

    rng = np.random.default_rng(seed)
    pos_idx = np.where(y == 1)[0]
    neg_idx = np.where(y == 0)[0]
    rng.shuffle(pos_idx)
    rng.shuffle(neg_idx)

    pos_props = rng.dirichlet(np.full(num_hospitals, dirichlet_alpha))
    neg_props = rng.dirichlet(np.full(num_hospitals, dirichlet_alpha))

    # Guarantee every hospital gets enough positive & negative cases to evaluate locally
    def _split_indices(
        indices: NDArray[np.int64], props: NDArray[np.float64]
    ) -> list[NDArray[np.int64]]:
        min_each = min(4, len(indices) // (num_hospitals * 2))
        counts = np.floor(props * (len(indices) - min_each * num_hospitals)).astype(int) + min_each
        diff = len(indices) - int(counts.sum())
        for i in range(abs(diff)):
            counts[i % num_hospitals] += 1 if diff > 0 else -1
        out: list[NDArray[np.int64]] = []
        cursor = 0
        for c in counts:
            out.append(indices[cursor : cursor + int(c)])
            cursor += int(c)
        return out

    pos_splits = _split_indices(pos_idx, pos_props)
    neg_splits = _split_indices(neg_idx, neg_props)

    partitions: list[HospitalPartition] = []
    for i in range(num_hospitals):
        combined = np.concatenate([pos_splits[i], neg_splits[i]])
        rng.shuffle(combined)
        n_val = max(2, int(round(len(combined) * val_fraction)))
        val_ids = combined[:n_val]
        train_ids = combined[n_val:]
        y_local_tr = y[train_ids]
        partitions.append(
            HospitalPartition(
                hospital_id=HOSPITAL_NAMES[i],
                x_train=x[train_ids].astype(np.float32),
                y_train=y_local_tr.astype(np.int64),
                x_val=x[val_ids].astype(np.float32),
                y_val=y[val_ids].astype(np.int64),
                positive_rate=round(float(y_local_tr.mean()), 4),
            )
        )
    return partitions


class HospitalFlowerClient(fl.client.NumPyClient):
    """Flower hospital client running local SGD or persistent-accountant Opacus DP-SGD."""

    def __init__(
        self,
        partition: HospitalPartition,
        *,
        local_epochs: int = 2,
        batch_size: int = 16,
        learning_rate: float = 0.05,
        dp_enabled: bool = False,
        noise_multiplier: float = 1.2,
        max_grad_norm: float = 1.0,
        delta: float = 1e-5,
        seed: int = 42,
    ) -> None:
        super().__init__()
        self.partition = partition
        self.local_epochs = local_epochs
        self.dp_enabled = dp_enabled
        self.delta = delta
        torch.manual_seed(seed)

        self.raw_model = DPClinicalRiskNet(int(partition.x_train.shape[1]))
        ds = TensorDataset(
            torch.from_numpy(partition.x_train),
            torch.from_numpy(partition.y_train.astype(np.float32)),
        )
        eff_batch = min(batch_size, max(8, len(ds) // 2))
        loader: DataLoader[tuple[torch.Tensor, ...]] = DataLoader(
            ds, batch_size=eff_batch, shuffle=True
        )
        optimizer = torch.optim.SGD(self.raw_model.parameters(), lr=learning_rate, momentum=0.8)
        self.criterion = nn.BCEWithLogitsLoss()
        self.privacy_engine: PrivacyEngine | None = None
        self.active_model: nn.Module = self.raw_model
        self.active_optimizer: Any = optimizer
        self.active_loader: Any = loader

        if dp_enabled:
            self.privacy_engine = PrivacyEngine(accountant="rdp")
            self.active_model, self.active_optimizer, self.active_loader = (
                self.privacy_engine.make_private(
                    module=self.raw_model,
                    optimizer=optimizer,
                    data_loader=loader,
                    noise_multiplier=noise_multiplier,
                    max_grad_norm=max_grad_norm,
                )
            )

    def get_parameters(self, config: dict[str, Any]) -> list[NDArray[np.float32]]:
        """Return current client parameters as NumPy arrays."""
        return extract_model_ndarrays(self.active_model)

    def fit(
        self,
        parameters: list[NDArray[np.float32]],
        config: dict[str, Any],
    ) -> tuple[list[NDArray[np.float32]], int, dict[str, Any]]:
        """Update local weights with global parameters and run local SGD/DP-SGD epochs."""
        load_model_ndarrays(self.active_model, parameters)
        self.active_model.train()

        # TODO(umar): Add FedProx proximal penalty term (mu / 2) * ||w - w_global||^2
        # to stabilize convergence under extreme hospital heterogeneity.
        # Set USE_REFERENCE_FEDAVG=0 when testing custom proximal updates.
        _use_ref = os.getenv("USE_REFERENCE_FEDAVG", "1") == "1"

        last_loss = 0.0
        steps = 0
        for _ in range(self.local_epochs):
            for xb, yb in self.active_loader:
                if xb.size(0) == 0:
                    continue
                self.active_optimizer.zero_grad()
                logits = self.active_model(xb)
                loss = self.criterion(logits, yb)
                loss.backward()
                self.active_optimizer.step()
                last_loss = float(loss.item())
                steps += 1

        eps_val: float | None = None
        if self.privacy_engine is not None and steps > 0:
            eps_val = float(self.privacy_engine.get_epsilon(delta=self.delta))
        metrics: dict[str, Any] = {"train_loss": round(last_loss, 4)}
        if eps_val is not None:
            metrics["epsilon"] = round(eps_val, 4)
        return self.get_parameters({}), len(self.partition.y_train), metrics

    def evaluate(
        self,
        parameters: list[NDArray[np.float32]],
        config: dict[str, Any],
    ) -> tuple[float, int, dict[str, Any]]:
        """Evaluate global weights on the hospital's held-out local validation slice."""
        load_model_ndarrays(self.active_model, parameters)
        self.raw_model.eval()
        with torch.no_grad():
            logits = self.raw_model(torch.from_numpy(self.partition.x_val))
            loss = float(
                self.criterion(
                    logits, torch.from_numpy(self.partition.y_val.astype(np.float32))
                ).item()
            )
            probs = torch.sigmoid(logits).cpu().numpy()
        acc = float(accuracy_score(self.partition.y_val, (probs >= 0.5).astype(int)))
        return loss, len(self.partition.y_val), {"accuracy": round(acc, 4)}


def _eval_global_params(
    arrays: list[NDArray[np.float32]],
    x_test: NDArray[np.float32],
    y_test: NDArray[np.int64],
) -> tuple[float, float, float]:
    model = DPClinicalRiskNet(int(x_test.shape[1]))
    load_model_ndarrays(model, arrays)
    model.eval()
    with torch.no_grad():
        probs = torch.sigmoid(model(torch.from_numpy(x_test))).cpu().numpy()
    acc = float(accuracy_score(y_test, (probs >= 0.5).astype(int)))
    auc = float(roc_auc_score(y_test, probs)) if len(np.unique(y_test)) == 2 else 0.5
    brier = float(brier_score_loss(y_test, np.clip(probs, 0.0, 1.0)))
    return round(acc, 4), round(auc, 4), round(brier, 4)


def run_flower_federated_simulation(
    partitions: list[HospitalPartition],
    x_test: NDArray[np.float32],
    y_test: NDArray[np.int64],
    *,
    num_rounds: int = 5,
    local_epochs: int = 2,
    dp_enabled: bool = False,
    noise_multiplier: float = 1.2,
    max_grad_norm: float = 1.0,
    delta: float = 1e-5,
    seed: int = 42,
) -> FederatedRunSummary:
    """Orchestrate multi-round Flower FedAvg across non-IID hospital clients."""
    clients = [
        HospitalFlowerClient(
            part,
            local_epochs=local_epochs,
            dp_enabled=dp_enabled,
            noise_multiplier=noise_multiplier,
            max_grad_norm=max_grad_norm,
            delta=delta,
            seed=seed + idx,
        )
        for idx, part in enumerate(partitions)
    ]
    proxies = [_InProcessClientProxy(c.partition.hospital_id) for c in clients]
    global_arrays = extract_model_ndarrays(DPClinicalRiskNet(int(x_test.shape[1])))
    global_params: Parameters = ndarrays_to_parameters(global_arrays)
    strategy = FedAvg(min_fit_clients=len(clients), min_available_clients=len(clients))

    history: list[RoundMetrics] = []
    client_eps: dict[str, float] = {}
    for rnd in range(1, num_rounds + 1):
        round_results: list[tuple[ClientProxy, FitRes]] = []
        curr_ndarrays = parameters_to_ndarrays(global_params)
        for proxy, client in zip(proxies, clients, strict=True):
            updated_weights, num_examples, metrics = client.fit(curr_ndarrays, {"round": rnd})
            if "epsilon" in metrics:
                client_eps[proxy.cid] = float(metrics["epsilon"])
            round_results.append(
                (
                    proxy,
                    FitRes(
                        status=Status(code=Code.OK, message="ok"),
                        parameters=ndarrays_to_parameters(updated_weights),
                        num_examples=num_examples,
                        metrics=metrics,
                    ),
                )
            )

        agg_params, _ = strategy.aggregate_fit(rnd, round_results, [])
        if agg_params is not None:
            global_params = agg_params
        global_ndarrays = [
            np.asarray(arr, dtype=np.float32) for arr in parameters_to_ndarrays(global_params)
        ]
        acc, auc, brier = _eval_global_params(global_ndarrays, x_test, y_test)
        history.append(
            RoundMetrics(
                round_num=rnd,
                global_accuracy=acc,
                global_roc_auc=auc,
                global_brier=brier,
                max_client_epsilon=round(max(client_eps.values()), 4) if client_eps else None,
            )
        )

    last = history[-1]
    return FederatedRunSummary(
        strategy="FedAvg + Opacus DP-SGD" if dp_enabled else "FedAvg",
        dp_enabled=dp_enabled,
        num_hospitals=len(partitions),
        num_rounds=num_rounds,
        hospital_positive_rates={p.hospital_id: p.positive_rate for p in partitions},
        final_accuracy=last.global_accuracy,
        final_roc_auc=last.global_roc_auc,
        final_brier=last.global_brier,
        max_client_epsilon=last.max_client_epsilon,
        client_epsilons=client_eps,
        delta=delta if dp_enabled else None,
        round_history=history,
    )


def compare_centralized_vs_federated(
    x_train: NDArray[np.float32],
    y_train: NDArray[np.int64],
    x_test: NDArray[np.float32],
    y_test: NDArray[np.int64],
    *,
    num_hospitals: int = 4,
    num_rounds: int = 5,
    noise_multiplier: float = 1.2,
    delta: float = 1e-5,
    seed: int = 42,
) -> FederatedBenchmarkReport:
    """Compare Centralized vs FedAvg vs FedAvg+DP on identical train/test cohorts."""
    _, central_res = train_centralized_torch_baseline(
        x_train,
        y_train,
        x_test,
        y_test,
        config=DPTrainingConfig(epochs=num_rounds, batch_size=32, seed=seed),
    )
    partitions = partition_non_iid_hospitals(
        x_train,
        y_train,
        num_hospitals=num_hospitals,
        dirichlet_alpha=0.6,
        seed=seed,
    )
    fed_nondp = run_flower_federated_simulation(
        partitions,
        x_test,
        y_test,
        num_rounds=num_rounds,
        dp_enabled=False,
        seed=seed,
    )
    fed_dp = run_flower_federated_simulation(
        partitions,
        x_test,
        y_test,
        num_rounds=num_rounds,
        dp_enabled=True,
        noise_multiplier=noise_multiplier,
        delta=delta,
        seed=seed,
    )
    auc_delta = round(fed_dp.final_roc_auc - central_res.roc_auc, 4)
    summary = (
        f"FedAvg+DP ({num_hospitals} non-IID hospitals, {num_rounds} rounds) achieved "
        f"AUROC={fed_dp.final_roc_auc:.3f} vs Centralized={central_res.roc_auc:.3f} "
        f"(delta={auc_delta:+.3f}) at max client epsilon={fed_dp.max_client_epsilon} "
        f"(delta={delta})."
    )
    return FederatedBenchmarkReport(
        centralized_accuracy=central_res.accuracy,
        centralized_roc_auc=central_res.roc_auc,
        centralized_brier=central_res.brier_score,
        fedavg_nondp=fed_nondp,
        fedavg_dp=fed_dp,
        utility_auc_delta_dp_vs_centralized=auc_delta,
        privacy_summary=summary,
    )
