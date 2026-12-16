"""Phase 12 verification test covering the one-command `make demo` smoke runner."""

from __future__ import annotations

import importlib.util
from pathlib import Path


def test_run_demo_smoke_executes_cleanly() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    demo_path = repo_root / "scripts" / "run_demo.py"
    spec = importlib.util.spec_from_file_location("run_demo", demo_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    summary = mod.run_end_to_end_demo(serve=False)
    assert summary["vitalsense_triage"] in {"routine", "see_doctor_soon", "urgent"}
    assert float(summary["pricemind_final_price"]) <= 1400.0
    assert int(summary["lab_slots_priced"]) == 18
    assert int(summary["monitoring_spans"]) >= 4
