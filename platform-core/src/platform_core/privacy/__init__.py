"""Privacy, de-identification, and Opacus DP-SGD utilities."""

from platform_core.privacy.dp_trainer import (
    DPClinicalRiskNet,
    DPTrainingConfig,
    DPTrainingResult,
    extract_model_ndarrays,
    load_model_ndarrays,
    train_centralized_torch_baseline,
    train_dp_sgd_classifier,
)
from platform_core.privacy.scrubber import (
    KAnonymityReport,
    check_k_anonymity,
    pseudonymize_columns,
    scrub_pii_text,
)

__all__ = [
    "DPClinicalRiskNet",
    "DPTrainingConfig",
    "DPTrainingResult",
    "KAnonymityReport",
    "check_k_anonymity",
    "extract_model_ndarrays",
    "load_model_ndarrays",
    "pseudonymize_columns",
    "scrub_pii_text",
    "train_centralized_torch_baseline",
    "train_dp_sgd_classifier",
]
