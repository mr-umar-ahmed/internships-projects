"""Flower multi-hospital federated learning simulation for VitalSense."""

from vitalsense.federated.simulation import (
    HOSPITAL_NAMES,
    FederatedBenchmarkReport,
    FederatedRunSummary,
    HospitalFlowerClient,
    HospitalPartition,
    RoundMetrics,
    compare_centralized_vs_federated,
    partition_non_iid_hospitals,
    run_flower_federated_simulation,
)

__all__ = [
    "HOSPITAL_NAMES",
    "FederatedBenchmarkReport",
    "FederatedRunSummary",
    "HospitalFlowerClient",
    "HospitalPartition",
    "RoundMetrics",
    "compare_centralized_vs_federated",
    "partition_non_iid_hospitals",
    "run_flower_federated_simulation",
]
