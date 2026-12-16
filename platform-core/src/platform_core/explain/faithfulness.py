"""Explanation faithfulness evaluation via deletion and insertion curves (CI-ready)."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from pydantic import BaseModel


class FaithfulnessReport(BaseModel):
    """Deletion & insertion curve AUCs comparing explanation ranking against random order."""

    deletion_auc: float
    insertion_auc: float
    random_deletion_auc: float
    random_insertion_auc: float
    deletion_curve: list[float]
    insertion_curve: list[float]
    passes_faithfulness: bool


def _curve_auc(curve: list[float]) -> float:
    x = np.linspace(0.0, 1.0, len(curve))
    return float(np.trapezoid(np.asarray(curve, dtype=float), x))


def compute_faithfulness_curves(
    predict_prob_fn: Callable[[np.ndarray], np.ndarray],
    x_instance: np.ndarray,
    baseline: np.ndarray,
    attributions: np.ndarray,
    *,
    seed: int = 42,
) -> FaithfulnessReport:
    """Compute deletion and insertion curves by progressively masking/inserting top-|attr| features."""
    x_row = np.asarray(x_instance, dtype=float).reshape(-1)
    base_row = np.asarray(baseline, dtype=float).reshape(-1)
    attrs = np.asarray(attributions, dtype=float).reshape(-1)
    n_features = len(x_row)
    if not (len(base_row) == n_features == len(attrs)) or n_features < 2:
        raise ValueError("x_instance, baseline, and attributions must match with >= 2 features")

    ranked_idx = list(np.argsort(-np.abs(attrs)))
    rng = np.random.default_rng(seed)
    random_idx = list(rng.permutation(n_features))

    def _run_order(order: list[int]) -> tuple[list[float], list[float]]:
        del_states = [x_row.copy()]
        ins_states = [base_row.copy()]
        cur_del = x_row.copy()
        cur_ins = base_row.copy()
        for idx in order:
            cur_del = cur_del.copy()
            cur_ins = cur_ins.copy()
            cur_del[idx] = base_row[idx]
            cur_ins[idx] = x_row[idx]
            del_states.append(cur_del)
            ins_states.append(cur_ins)

        del_probs = [float(p) for p in predict_prob_fn(np.vstack(del_states))]
        ins_probs = [float(p) for p in predict_prob_fn(np.vstack(ins_states))]
        return del_probs, ins_probs

    del_curve, ins_curve = _run_order(ranked_idx)
    rand_del_curve, rand_ins_curve = _run_order(random_idx)

    del_auc = _curve_auc(del_curve)
    ins_auc = _curve_auc(ins_curve)
    rand_del_auc = _curve_auc(rand_del_curve)
    rand_ins_auc = _curve_auc(rand_ins_curve)

    # Faithfulness holds when ranked attributions cause sharper deletion drop OR faster insertion rise
    passes = (del_auc <= rand_del_auc + 1e-4) or (ins_auc >= rand_ins_auc - 1e-4)
    return FaithfulnessReport(
        deletion_auc=round(del_auc, 6),
        insertion_auc=round(ins_auc, 6),
        random_deletion_auc=round(rand_del_auc, 6),
        random_insertion_auc=round(rand_ins_auc, 6),
        deletion_curve=[round(v, 4) for v in del_curve],
        insertion_curve=[round(v, 4) for v in ins_curve],
        passes_faithfulness=bool(passes),
    )
