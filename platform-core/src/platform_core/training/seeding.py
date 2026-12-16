"""Deterministic seed utilities for reproducible ML experiments."""

from __future__ import annotations

import importlib
import importlib.util
import os
import random

import numpy as np


def set_global_seed(seed: int, *, deterministic_torch: bool = True) -> int:
    """Set Python, NumPy, and (when installed) PyTorch RNG seeds for reproducibility."""
    os.environ["PYTHONHASHSEED"] = str(seed)
    random.seed(seed)
    np.random.seed(seed)

    if importlib.util.find_spec("torch") is not None:
        torch = importlib.import_module("torch")
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
        if deterministic_torch and hasattr(torch, "use_deterministic_algorithms"):
            torch.use_deterministic_algorithms(True, warn_only=True)

    return seed
