"""Tests for PriceMind synthetic fixtures and Kaggle credential gating."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from pricemind.data import download


def test_generate_synthetic_fixtures_deterministic_and_valid(tmp_path: Path) -> None:
    olist_path = download.generate_synthetic_olist(tmp_path, n_rows=30, seed=7)
    m5_path = download.generate_synthetic_m5(tmp_path, n_days=14, seed=7)
    rr_path = download.generate_synthetic_retailrocket(tmp_path, n_events=40, seed=7)

    assert len(pd.read_csv(olist_path)) == 30
    assert len(pd.read_csv(m5_path)) == 28
    assert len(pd.read_csv(rr_path)) == 40


def test_kaggle_downloader_credential_gating_and_mocked_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("KAGGLE_USERNAME", raising=False)
    monkeypatch.delenv("KAGGLE_KEY", raising=False)
    missing_json = tmp_path / "missing_kaggle.json"
    assert not download.has_kaggle_credentials(missing_json)

    with pytest.raises(download.KaggleCredentialError, match="Kaggle credentials missing"):
        download.download_kaggle_dataset("olist", tmp_path, kaggle_json_path=missing_json)

    with pytest.raises(ValueError, match="Unknown dataset key"):
        download.download_kaggle_dataset("unknown_dataset", tmp_path, kaggle_json_path=missing_json)

    monkeypatch.setenv("KAGGLE_USERNAME", "demo_user")
    monkeypatch.setenv("KAGGLE_KEY", "demo_key")
    assert download.has_kaggle_credentials(missing_json)

    calls: list[list[str]] = []

    def fake_run(cmd: list[str], check: bool) -> SimpleNamespace:
        calls.append(cmd)
        assert check is True
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(subprocess, "run", fake_run)
    out = download.download_kaggle_dataset("olist", tmp_path / "olist_out")
    assert out.exists()
    assert len(calls) == 1
    assert "olistbr/brazilian-ecommerce" in calls[0]


def test_download_cli_synthetic(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        ["download", "--mode", "synthetic", "--output-dir", str(tmp_path)],
    )
    assert download.main() == 0
    assert (tmp_path / "olist_synthetic.csv").exists()
    assert (tmp_path / "m5_synthetic.csv").exists()
    assert (tmp_path / "retailrocket_synthetic.csv").exists()
