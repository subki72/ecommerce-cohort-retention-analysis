"""Offline tests for CLI entrypoint, config validation, and patched notebook."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import pytest

import main as cli_main
from src.ecommerce_retention.config import load_settings


def test_cli_health_check_emits_valid_json(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify main.py --health exits cleanly with JSON metadata."""
    # Arrange & Act
    exit_code = cli_main.main(["--health"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    # Assert
    assert exit_code == 0
    assert payload["status"] == "ok"
    assert payload["service"] == "ecommerce-cohort-retention-analysis"


def test_cli_demo_missing_csv_fallback_writes_artifacts(tmp_path: Path) -> None:
    """Verify CLI --demo falls back to synthetic data and writes PNG/JSON/MD."""
    # Arrange
    missing_csv = tmp_path / "absent.csv"
    chart_out = tmp_path / "out" / "chart.png"
    json_out = tmp_path / "out" / "summary.json"
    md_out = tmp_path / "out" / "summary.md"

    # Act
    exit_code = cli_main.main(
        [
            "--demo",
            "--csv",
            str(missing_csv),
            "--rows",
            "300",
            "--seed",
            "42",
            "--output-chart",
            str(chart_out),
            "--output-json",
            str(json_out),
            "--output-md",
            str(md_out),
        ]
    )

    # Assert
    assert exit_code == 0
    assert chart_out.is_file() and chart_out.stat().st_size > 5000
    parsed = json.loads(json_out.read_text(encoding="utf-8"))
    assert parsed["source"] == "synthetic_fallback"
    assert "# E-Commerce Cohort Retention Summary" in md_out.read_text(encoding="utf-8")


def test_cli_demo_synthetic_output_dir_writes_default_chart(tmp_path: Path) -> None:
    """Verify CLI --demo --synthetic --output-dir matches CI smoke contract."""
    out_dir = tmp_path / "retention-ci-out"

    exit_code = cli_main.main(["--demo", "--synthetic", "--output-dir", str(out_dir)])

    assert exit_code == 0
    assert (out_dir / "cohort_retention_heatmap.png").is_file()


def test_config_and_cli_reject_invalid_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify invalid numeric or log-level env vars fail loudly and cleanly."""
    # Arrange
    monkeypatch.setenv("RETENTION_SYNTHETIC_ROWS", "-5")

    # Act & Assert
    with pytest.raises(ValueError, match="RETENTION_SYNTHETIC_ROWS"):
        load_settings(load_env_file=False)
    assert cli_main.main(["--health"]) == 2

    monkeypatch.setenv("RETENTION_SYNTHETIC_ROWS", "500")
    monkeypatch.setenv("LOG_LEVEL", "INVALID")
    with pytest.raises(ValueError, match="LOG_LEVEL"):
        load_settings(load_env_file=False)


def _notebook_dirty_sample() -> pd.DataFrame:
    """Build dirty DataFrame verifying patched notebook clean_data() guards."""
    return pd.DataFrame(
        [
            {
                "order_id": "1001",
                "product_code": "SKU1",
                "order_date": "2010-01-10",
                "quantity": 2,
                "unit_price": 10.0,
                "customer_id": "501",
            },
            {
                "order_id": "C1002",
                "product_code": "SKU2",
                "order_date": "2010-01-10",
                "quantity": 2,
                "unit_price": 10.0,
                "customer_id": 502,
            },
            {
                "order_id": "1003",
                "product_code": "TEST01",
                "order_date": "2010-01-10",
                "quantity": 2,
                "unit_price": 10.0,
                "customer_id": 503,
            },
            {
                "order_id": "1004",
                "product_code": "SKU3",
                "order_date": "2010-01-10",
                "quantity": 2,
                "unit_price": 0.0,
                "customer_id": 504,
            },
            {
                "order_id": "1005",
                "product_code": "SKU4",
                "order_date": "bad-date",
                "quantity": 2,
                "unit_price": 5.0,
                "customer_id": "bad_id",
            },
        ]
    )


def test_patched_notebook_etl_and_missing_csv_fallback(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Verify Retention_Analysis.ipynb runs headless with patched ETL & fallback."""
    # Arrange
    matplotlib.use("Agg")
    monkeypatch.setattr(plt, "show", lambda: None)
    monkeypatch.chdir(tmp_path)

    nb_path = Path(__file__).resolve().parents[1] / "Retention_Analysis.ipynb"
    notebook = json.loads(nb_path.read_text(encoding="utf-8"))
    namespace: dict[str, Any] = {}

    # Act: execute code cells in tmp_path where CSV does not exist
    for cell in notebook["cells"]:
        if cell.get("cell_type") == "code":
            code = "".join(cell.get("source", []))
            exec(compile(code, str(nb_path), "exec"), namespace)  # noqa: S102

    # Assert: fallback ran and clean_data handles unit_price <= 0 & malformed IDs
    assert "cohort_counts" in namespace
    assert not namespace["cohort_counts"].empty
    cleaned_sample = namespace["clean_data"](_notebook_dirty_sample())
    assert len(cleaned_sample) == 1
    assert cleaned_sample.iloc[0]["customer_id"] == "501"
