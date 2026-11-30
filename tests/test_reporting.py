"""Offline unit tests for headless heatmap rendering and report formatting."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from src.ecommerce_retention.cohort import analyze_cohorts
from src.ecommerce_retention.etl import (
    clean_retail_data_with_stats,
    generate_synthetic_retail_orders,
)
from src.ecommerce_retention.reporting import (
    format_summary_json,
    format_summary_markdown,
    render_cohort_heatmap,
    serialize_retention_matrix,
)


def test_render_cohort_heatmap_saves_valid_png_headless(tmp_path: Path) -> None:
    """Verify headless Agg renderer exports valid non-empty PNG chart."""
    # Arrange
    raw_df = generate_synthetic_retail_orders(num_rows=360, seed=42, months=6)
    clean_df, _ = clean_retail_data_with_stats(raw_df)
    analysis = analyze_cohorts(clean_df)
    dest = tmp_path / "charts" / "cohort_heatmap.png"

    # Act
    saved_path = render_cohort_heatmap(
        analysis.cohort_counts,
        analysis.retention_matrix,
        dest,
    )

    # Assert
    assert saved_path == dest
    assert saved_path.is_file()
    raw_bytes = saved_path.read_bytes()
    assert raw_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    assert len(raw_bytes) > 5000


def test_render_cohort_heatmap_raises_on_empty_matrix(tmp_path: Path) -> None:
    """Verify empty cohort data raises ValueError cleanly."""
    # Arrange
    empty = pd.DataFrame()

    # Act & Assert
    with pytest.raises(ValueError, match="empty cohort data"):
        render_cohort_heatmap(empty, empty, tmp_path / "empty.png")


def test_format_summary_json_and_markdown_round_trip() -> None:
    """Verify summary formatters output valid JSON and structured Markdown."""
    # Arrange
    raw_df = generate_synthetic_retail_orders(num_rows=400, seed=7, months=6)
    clean_df, stats = clean_retail_data_with_stats(raw_df)
    analysis = analyze_cohorts(clean_df)

    # Act
    payload = format_summary_json(analysis, cleaning_stats=stats, source="synthetic")
    dumped = json.dumps(payload, allow_nan=False)
    loaded = json.loads(dumped)
    markdown = format_summary_markdown(
        analysis, cleaning_stats=stats, source="synthetic"
    )

    # Assert
    assert loaded["source"] == "synthetic"
    assert loaded["cleaning_stats"]["raw_rows"] == 400
    assert len(loaded["cohort_sizes"]) == 6
    assert "# E-Commerce Cohort Retention Summary" in markdown
    assert "## ETL Summary" in markdown
    assert "## Cohort Sizes" in markdown
    assert "## Executive Insights" in markdown
    assert serialize_retention_matrix(pd.DataFrame()) == {}
