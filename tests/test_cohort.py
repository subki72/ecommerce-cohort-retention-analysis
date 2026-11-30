"""Offline unit tests for cohort matrix building and retention analytics."""

from __future__ import annotations

import math

import pandas as pd
import pytest

from src.ecommerce_retention.cohort import (
    analyze_cohorts,
    build_cohort_counts,
    compute_retention_matrix,
)


def _sample_clean_orders() -> pd.DataFrame:
    """Create deterministic cleaned transactions spanning 3 cohorts."""
    return pd.DataFrame(
        [
            {"order_date": pd.Timestamp("2010-01-05"), "customer_id": "1"},
            {"order_date": pd.Timestamp("2010-02-05"), "customer_id": "1"},
            {"order_date": pd.Timestamp("2010-03-05"), "customer_id": "1"},
            {"order_date": pd.Timestamp("2010-01-12"), "customer_id": "2"},
            {"order_date": pd.Timestamp("2010-02-10"), "customer_id": "3"},
            {"order_date": pd.Timestamp("2010-03-14"), "customer_id": "3"},
            {"order_date": pd.Timestamp("2010-02-20"), "customer_id": "4"},
            {"order_date": pd.Timestamp("2010-03-19"), "customer_id": "5"},
        ]
    )


def test_build_cohort_counts_and_retention_matrix_exact_values() -> None:
    """Verify Month-1..3 cohort counts and retention rates match hand calculation."""
    # Arrange
    clean_df = _sample_clean_orders()

    # Act
    counts = build_cohort_counts(clean_df)
    retention = compute_retention_matrix(counts)

    # Assert
    assert counts.shape == (3, 3)
    assert list(retention.index) == ["2010-01", "2010-02", "2010-03"]
    assert retention.loc["2010-01", 1] == pytest.approx(1.0)
    assert retention.loc["2010-01", 2] == pytest.approx(0.5)
    assert retention.loc["2010-01", 3] == pytest.approx(0.5)
    assert retention.loc["2010-02", 1] == pytest.approx(1.0)
    assert retention.loc["2010-02", 2] == pytest.approx(0.5)


def test_compute_retention_matrix_guards_zero_baseline_division() -> None:
    """Verify zero Month-1 baseline size produces NaN instead of inf or crash."""
    # Arrange
    idx = pd.to_datetime(["2010-01-01", "2010-02-01"])
    counts = pd.DataFrame({1: [0, 4], 2: [0, 2]}, index=idx)

    # Act
    retention = compute_retention_matrix(counts)

    # Assert
    assert math.isnan(float(retention.loc["2010-01", 1]))
    assert math.isnan(float(retention.loc["2010-01", 2]))
    assert retention.loc["2010-02", 1] == pytest.approx(1.0)
    assert retention.loc["2010-02", 2] == pytest.approx(0.5)


def test_analyze_cohorts_handles_empty_and_missing_columns() -> None:
    """Verify empty clean DataFrame returns insufficient_data cleanly."""
    # Arrange
    empty_df = pd.DataFrame(columns=["order_date", "customer_id"])

    # Act
    result = analyze_cohorts(empty_df)

    # Assert
    assert result.cohort_counts.empty
    assert result.retention_matrix.empty
    assert result.acquisition_trend == "insufficient_data"
    assert result.retention_health == "insufficient_data"
    with pytest.raises(ValueError, match="Missing required cohort columns"):
        build_cohort_counts(pd.DataFrame([{"order_date": "2010-01-01"}]))


def test_analyze_cohorts_diagnoses_declining_and_growing_trends() -> None:
    """Verify acquisition_trend and retention_health classification thresholds."""
    # Arrange: declining acquisition (4 -> 1) and strong retention (50%)
    rows_declining = [
        {"order_date": pd.Timestamp("2010-01-02"), "customer_id": "1"},
        {"order_date": pd.Timestamp("2010-02-02"), "customer_id": "1"},
        {"order_date": pd.Timestamp("2010-01-03"), "customer_id": "2"},
        {"order_date": pd.Timestamp("2010-02-03"), "customer_id": "2"},
        {"order_date": pd.Timestamp("2010-01-04"), "customer_id": "3"},
        {"order_date": pd.Timestamp("2010-01-05"), "customer_id": "4"},
        {"order_date": pd.Timestamp("2010-02-10"), "customer_id": "5"},
    ]
    rows_growing = [
        {"order_date": pd.Timestamp("2010-01-02"), "customer_id": "1"},
        {"order_date": pd.Timestamp("2010-02-02"), "customer_id": "2"},
        {"order_date": pd.Timestamp("2010-02-03"), "customer_id": "3"},
        {"order_date": pd.Timestamp("2010-02-04"), "customer_id": "4"},
    ]

    # Act
    res_declining = analyze_cohorts(pd.DataFrame(rows_declining))
    res_growing = analyze_cohorts(pd.DataFrame(rows_growing))

    # Assert
    assert res_declining.acquisition_trend == "declining"
    assert res_declining.retention_health == "strong"
    assert res_growing.acquisition_trend == "growing"
    assert res_growing.retention_health == "insufficient_data"
