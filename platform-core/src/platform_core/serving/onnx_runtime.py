"""ONNX Runtime export, dynamic INT8 quantization, and CPU latency benchmarking."""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
import torch
import torch.nn as nn
from numpy.typing import NDArray
from onnxruntime.quantization import QuantType, quantize_dynamic
from pydantic import BaseModel


class ONNXExportReport(BaseModel):
    """Export, quantization parity, and CPU p50/p95 latency verification summary."""

    model_name: str
    fp32_path: str
    int8_path: str
    fp32_kb: float
    int8_kb: float
    max_abs_diff_fp32_vs_torch: float
    max_abs_diff_int8_vs_fp32: float
    p50_latency_ms: float
    p95_latency_ms: float


class ONNXPredictor:
    """Thin CPU ONNX Runtime session wrapper with deterministic numpy output."""

    def __init__(self, model_path: str | Path) -> None:
        self.model_path = str(model_path)
        self.session = ort.InferenceSession(self.model_path, providers=["CPUExecutionProvider"])
        self.input_name = self.session.get_inputs()[0].name
        self.output_name = self.session.get_outputs()[0].name

    def predict(self, x: NDArray[np.float32]) -> NDArray[np.float32]:
        """Run batched CPU ONNX inference."""
        arr = np.asarray(x, dtype=np.float32)
        out = self.session.run([self.output_name], {self.input_name: arr})[0]
        return np.asarray(out, dtype=np.float32)


def export_and_quantize_onnx(
    model: nn.Module,
    sample_input: torch.Tensor,
    output_dir: str | Path,
    *,
    model_name: str = "vitalsense_risk",
    benchmark_runs: int = 40,
) -> ONNXExportReport:
    """Export PyTorch module to FP32 ONNX + INT8 quantized ONNX and benchmark latency."""
    out_root = Path(output_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    fp32_path = out_root / f"{model_name}.onnx"
    int8_path = out_root / f"{model_name}.int8.onnx"

    target = getattr(model, "_module", model)
    target.eval()
    sample = sample_input.detach().cpu().to(torch.float32)

    with torch.no_grad():
        torch_out = target(sample).cpu().numpy().astype(np.float32)

    torch.onnx.export(
        target,
        (sample,),
        str(fp32_path),
        input_names=["features"],
        output_names=["logits"],
        dynamic_axes={"features": {0: "batch"}, "logits": {0: "batch"}},
        dynamo=False,
    )
    quantize_dynamic(str(fp32_path), str(int8_path), weight_type=QuantType.QInt8)

    fp32_sess = ONNXPredictor(fp32_path)
    int8_sess = ONNXPredictor(int8_path)
    sample_np = sample.numpy()
    fp32_out = fp32_sess.predict(sample_np)
    int8_out = int8_sess.predict(sample_np)

    latencies_ms: list[float] = []
    for _ in range(max(10, benchmark_runs)):
        t0 = time.perf_counter()
        _ = int8_sess.predict(sample_np)
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)

    p50 = float(np.percentile(latencies_ms, 50))
    p95 = float(np.percentile(latencies_ms, 95))
    return ONNXExportReport(
        model_name=model_name,
        fp32_path=str(fp32_path),
        int8_path=str(int8_path),
        fp32_kb=round(fp32_path.stat().st_size / 1024.0, 2),
        int8_kb=round(int8_path.stat().st_size / 1024.0, 2),
        max_abs_diff_fp32_vs_torch=round(float(np.max(np.abs(fp32_out - torch_out))), 6),
        max_abs_diff_int8_vs_fp32=round(float(np.max(np.abs(int8_out - fp32_out))), 6),
        p50_latency_ms=round(p50, 3),
        p95_latency_ms=round(p95, 3),
    )
