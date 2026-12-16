"""Tests for VitalSense dataset auditing, synthetic Indian cohort generation, and MIMIC stub."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from vitalsense import DISCLAIMER
from vitalsense.data import audit, download


def test_disclaimer_present() -> None:
    assert "NOT A MEDICAL DEVICE" in DISCLAIMER


def test_audit_legacy_datasets_all_pass(tmp_path: Path) -> None:
    reports = audit.audit_legacy_datasets(output_dir=tmp_path)
    assert len(reports) == 4
    assert all(r.valid for r in reports)
    assert (tmp_path / "pima_diabetes.csv").exists()
    assert (tmp_path / "statlog_heart_disease.csv").exists()
    assert (tmp_path / "uci_ckd.csv").exists()
    assert (tmp_path / "healthcare_stroke.csv").exists()


def test_audit_cli_entrypoint(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["audit", "--export-dir", str(tmp_path)])
    assert audit.main() == 0
    assert (tmp_path / "pima_diabetes.csv").exists()


def test_generate_synthea_indian_cohort_deterministic(tmp_path: Path) -> None:
    root = audit.find_repo_root()
    cfg = root / "products" / "vitalsense" / "configs" / "synthea_indian_cohort.json"
    cohort_1, vitals_1 = download.generate_synthea_indian_cohort(
        cfg, tmp_path / "run1", num_patients=25
    )
    cohort_2, vitals_2 = download.generate_synthea_indian_cohort(
        cfg, tmp_path / "run2", num_patients=25
    )

    assert cohort_1.read_text(encoding="utf-8") == cohort_2.read_text(encoding="utf-8")
    assert vitals_1.read_text(encoding="utf-8") == vitals_2.read_text(encoding="utf-8")


def test_download_uci_cleveland_mocked(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sample_body = "63.0,1.0,1.0,145.0,233.0,1.0,2.0,150.0,0.0,2.3,3.0,0.0,6.0,0\n"

    def fake_get(url: str, timeout: float, follow_redirects: bool) -> SimpleNamespace:
        assert "processed.cleveland.data" in url
        return SimpleNamespace(text=sample_body, raise_for_status=lambda: None)

    monkeypatch.setattr(httpx, "get", fake_get)
    out = download.download_uci_cleveland(tmp_path / "cleveland.csv")
    assert out.exists()
    assert ",0\n" in out.read_text(encoding="utf-8")


def test_download_cli_synthea(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        ["download", "--dataset", "synthea", "--output-dir", str(tmp_path), "--num-patients", "10"],
    )
    assert download.main() == 0
    assert (tmp_path / "synthea_indian_cohort.csv").exists()


def test_mimic_stub_behaviour(tmp_path: Path) -> None:
    with pytest.raises(download.MimicCredentialError, match="PhysioNet"):
        download.load_mimic_stub(None)

    with pytest.raises(download.MimicCredentialError, match="admissions.csv"):
        download.load_mimic_stub(tmp_path)

    admissions = tmp_path / "admissions.csv"
    admissions.write_text("subject_id,hadm_id\n1,10\n", encoding="utf-8")
    loaded = download.load_mimic_stub(tmp_path)
    assert len(loaded) == 1
