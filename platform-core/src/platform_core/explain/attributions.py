"""Unified global and local attribution utilities: SHAP, LIME, and Integrated Gradients."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np
import shap
import torch
from captum.attr import IntegratedGradients
from lime.lime_tabular import LimeTabularExplainer
from pydantic import BaseModel, Field


class FeatureAttribution(BaseModel):
    """Single feature attribution score for a local explanation."""

    feature: str
    value: float
    attribution: float


class LocalExplanation(BaseModel):
    """Structured local explanation for one prediction."""

    method: str
    base_value: float
    predicted_value: float
    attributions: list[FeatureAttribution] = Field(default_factory=list)


class GlobalImportance(BaseModel):
    """Global mean absolute feature importance across a cohort."""

    feature: str
    mean_abs_attribution: float


def _extract_positive_shap_matrix(raw_values: Any) -> np.ndarray:
    arr = np.asarray(raw_values, dtype=float)
    if arr.ndim == 3:
        # Multi-class/binary shape (n_samples, n_features, 2) -> positive class 1
        return arr[:, :, 1]
    if arr.ndim == 2:
        return arr
    return arr.reshape(1, -1)


def _extract_base_value(expected_value: Any) -> float:
    if isinstance(expected_value, (list, tuple, np.ndarray)):
        flat = np.asarray(expected_value, dtype=float).reshape(-1)
        return float(flat[1] if len(flat) >= 2 else flat[0])
    return float(expected_value)


def compute_shap_explanations(
    model: Any,
    x_background: np.ndarray,
    x_explain: np.ndarray,
    feature_names: list[str],
    *,
    max_background: int = 50,
) -> tuple[list[LocalExplanation], list[GlobalImportance]]:
    """Compute local and global SHAP attributions for tree, linear, or black-box models."""
    bg = np.asarray(x_background, dtype=float)[:max_background]
    target = np.asarray(x_explain, dtype=float)
    if target.ndim == 1:
        target = target.reshape(1, -1)

    model_cls = type(model).__name__.lower()
    if any(k in model_cls for k in ("xgb", "lgbm", "catboost", "forest", "tree", "gradient")):
        explainer: Any = shap.TreeExplainer(model)
        shap_vals = _extract_positive_shap_matrix(explainer.shap_values(target))
        base_val = _extract_base_value(explainer.expected_value)
    elif hasattr(model, "predict_proba"):
        explainer = shap.KernelExplainer(lambda z: model.predict_proba(z)[:, 1], bg)
        shap_vals = _extract_positive_shap_matrix(explainer.shap_values(target, nsamples=64))
        base_val = _extract_base_value(explainer.expected_value)
    else:
        explainer = shap.KernelExplainer(model, bg)
        shap_vals = _extract_positive_shap_matrix(explainer.shap_values(target, nsamples=64))
        base_val = _extract_base_value(explainer.expected_value)

    if hasattr(model, "predict_proba"):
        preds = np.asarray(model.predict_proba(target)[:, 1], dtype=float)
    else:
        preds = base_val + shap_vals.sum(axis=1)

    locals_out: list[LocalExplanation] = []
    for row_idx in range(target.shape[0]):
        items = [
            FeatureAttribution(
                feature=feature_names[col_idx],
                value=round(float(target[row_idx, col_idx]), 4),
                attribution=round(float(shap_vals[row_idx, col_idx]), 6),
            )
            for col_idx in range(len(feature_names))
        ]
        items.sort(key=lambda a: abs(a.attribution), reverse=True)
        locals_out.append(
            LocalExplanation(
                method="shap",
                base_value=round(base_val, 6),
                predicted_value=round(float(preds[row_idx]), 6),
                attributions=items,
            )
        )

    mean_abs = np.abs(shap_vals).mean(axis=0)
    globals_out = [
        GlobalImportance(
            feature=feature_names[i],
            mean_abs_attribution=round(float(mean_abs[i]), 6),
        )
        for i in range(len(feature_names))
    ]
    globals_out.sort(key=lambda g: g.mean_abs_attribution, reverse=True)
    return locals_out, globals_out


def compute_lime_explanation(
    predict_proba_fn: Callable[[np.ndarray], np.ndarray],
    x_train: np.ndarray,
    x_instance: np.ndarray,
    feature_names: list[str],
    *,
    num_features: int | None = None,
    num_samples: int = 250,
    seed: int = 42,
) -> LocalExplanation:
    """Compute a local LIME linear-surrogate explanation for a single instance."""
    x_tr = np.asarray(x_train, dtype=float)
    x_row = np.asarray(x_instance, dtype=float).reshape(-1)
    k = num_features or len(feature_names)

    explainer = LimeTabularExplainer(
        training_data=x_tr,
        feature_names=feature_names,
        class_names=["negative", "positive"],
        mode="classification",
        discretize_continuous=False,
        random_state=seed,
    )
    exp = explainer.explain_instance(
        x_row,
        predict_proba_fn,
        num_features=k,
        num_samples=num_samples,
        labels=(1,),
    )
    weight_map = dict(exp.local_exp[1])
    pred_prob = float(predict_proba_fn(x_row.reshape(1, -1))[0, 1])

    items = [
        FeatureAttribution(
            feature=feature_names[idx],
            value=round(float(x_row[idx]), 4),
            attribution=round(float(weight_map.get(idx, 0.0)), 6),
        )
        for idx in range(len(feature_names))
    ]
    items.sort(key=lambda a: abs(a.attribution), reverse=True)
    return LocalExplanation(
        method="lime",
        base_value=round(float(exp.intercept[1]), 6),
        predicted_value=round(pred_prob, 6),
        attributions=items,
    )


def compute_integrated_gradients(
    forward_fn: Callable[[torch.Tensor], torch.Tensor],
    x_input: torch.Tensor,
    feature_names: list[str],
    *,
    baseline: torch.Tensor | None = None,
    target: int | None = None,
    n_steps: int = 32,
) -> LocalExplanation:
    """Compute Captum Integrated Gradients attributions for a PyTorch model."""
    x_t = x_input.detach().clone().float()
    if x_t.ndim == 1:
        x_t = x_t.unsqueeze(0)
    base_t = torch.zeros_like(x_t) if baseline is None else baseline.detach().clone().float()
    if base_t.ndim == 1:
        base_t = base_t.unsqueeze(0)

    ig = IntegratedGradients(forward_fn)
    attr_t, _ = ig.attribute(
        x_t,
        baselines=base_t,
        target=target,
        n_steps=n_steps,
        return_convergence_delta=True,
    )
    attr_np = attr_t.detach().cpu().numpy().reshape(-1)
    x_np = x_t.detach().cpu().numpy().reshape(-1)

    with torch.no_grad():
        pred_out = forward_fn(x_t)
        base_out = forward_fn(base_t)
        if pred_out.ndim == 2 and target is not None:
            pred_val = float(pred_out[0, target].item())
            base_val = float(base_out[0, target].item())
        else:
            pred_val = float(pred_out.reshape(-1)[0].item())
            base_val = float(base_out.reshape(-1)[0].item())

    items = [
        FeatureAttribution(
            feature=feature_names[i],
            value=round(float(x_np[i]), 4),
            attribution=round(float(attr_np[i]), 6),
        )
        for i in range(len(feature_names))
    ]
    items.sort(key=lambda a: abs(a.attribution), reverse=True)
    return LocalExplanation(
        method="integrated_gradients",
        base_value=round(base_val, 6),
        predicted_value=round(pred_val, 6),
        attributions=items,
    )
