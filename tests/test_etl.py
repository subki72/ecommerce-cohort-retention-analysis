"""Offline unit tests for retail ETL generation, loading, and cleaning."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.ecommerce_retention.etl import (
    clean_retail_data,
    clean_retail_data_with_stats,
    generate_synthetic_retail_orders,
    load_retail_data,
    orders_records_to_dataframe,
)


def _dirty_filter_rows() -> list[dict[str, object]]:
    """Build test rows covering C-cancelled, TEST SKU, and non-positive rules."""
    return [
        {
            "order_id": "5001",
            "product_code": "SKU10",
            "order_date": "2010-01-15",
            "quantity": 3,
            "unit_price": 12.5,
            "customer_id": 1001,
        },
        {
            "order_id": "C5002",
            "product_code": "SKU10",
            "order_date": "2010-01-16",
            "quantity": 2,
            "unit_price": 12.5,
            "customer_id": 1002,
        },
        {
            "order_id": " c5003",
            "product_code": "SKU11",
            "order_date": "2010-01-17",
            "quantity": 1,
            "unit_price": 5.0,
            "customer_id": 1003,
        },
        {
            "order_id": "5004",
            "product_code": "TEST-ITEM",
            "order_date": "2010-01-18",
            "quantity": 1,
            "unit_price": 9.0,
            "customer_id": 1004,
        },
        {
            "order_id": "5005",
            "product_code": "SKU12",
            "order_date": "2010-01-19",
            "quantity": 0,
            "unit_price": 10.0,
            "customer_id": 1005,
        },
        {
            "order_id": "5006",
            "product_code": "SKU13",
            "order_date": "2010-01-20",
            "quantity": 2,
            "unit_price": 0.0,
            "customer_id": 1006,
        },
        {
            "order_id": "5007",
            "product_code": "SKU14",
            "order_date": "2010-01-21",
            "quantity": 2,
            "unit_price": -4.0,
            "customer_id": 1007,
        },
    ]


def test_clean_retail_data_filters_cancelled_test_and_non_positive() -> None:
    """Verify ETL strips C-cancelled orders, TEST SKUs, and qty/unit_price <= 0."""
    # Arrange
    raw = pd.DataFrame(_dirty_filter_rows())

    # Act
    cleaned, stats = clean_retail_data_with_stats(raw)

    # Assert
    assert len(cleaned) == 1
    assert cleaned.iloc[0]["order_id"] == "5001"
    assert cleaned.iloc[0]["customer_id"] == "1001"
    assert stats.removed_cancelled_orders == 2
    assert stats.removed_test_items == 1
    assert stats.removed_non_positive_qty_or_price == 3


def _malformed_id_date_rows() -> list[dict[str, object]]:
    """Build test rows covering float/string IDs and invalid dates/IDs."""
    return [
        {
            "order_id": "5100",
            "product_code": "SKU20",
            "order_date": "2010-02-01",
            "quantity": 1,
            "customer_id": 2001.0,
        },
        {
            "order_id": "5101",
            "product_code": "SKU21",
            "order_date": "2010-02-02",
            "quantity": 2,
            "customer_id": "2002",
        },
        {
            "order_id": "5102",
            "product_code": "SKU22",
            "order_date": "2010-02-03",
            "quantity": 1,
            "customer_id": "bad_customer",
        },
        {
            "order_id": "5103",
            "product_code": "SKU23",
            "order_date": "not-a-valid-date",
            "quantity": 1,
            "customer_id": 2003,
        },
        {
            "order_id": "5104",
            "product_code": "SKU24",
            "order_date": "2010-02-04",
            "quantity": 1,
            "customer_id": None,
        },
    ]


def test_clean_retail_data_handles_malformed_ids_dates_and_no_unit_price() -> None:
    """Verify float/string customer_ids normalize safely and bad dates/IDs drop."""
    # Arrange
    raw = pd.DataFrame(_malformed_id_date_rows())

    # Act
    cleaned, stats = clean_retail_data_with_stats(raw)

    # Assert
    assert list(cleaned["customer_id"]) == ["2001", "2002"]
    assert stats.removed_invalid_dates == 1
    assert stats.removed_missing_customer_id == 2


def test_clean_retail_data_validates_columns_and_empty_frame() -> None:
    """Verify empty frames pass cleanly and missing required columns raise."""
    # Arrange
    empty_df = pd.DataFrame(
        columns=["order_id", "product_code", "order_date", "quantity", "customer_id"]
    )
    bad_df = pd.DataFrame([{"order_id": "1"}])

    # Act
    cleaned_empty = clean_retail_data(empty_df)

    # Assert
    assert cleaned_empty.empty
    with pytest.raises(ValueError, match="Missing required order columns"):
        clean_retail_data(bad_df)


def test_generate_synthetic_retail_orders_is_deterministic() -> None:
    """Verify synthetic generator reproducibility, row counts, and guardrails."""
    # Arrange & Act
    df_a = generate_synthetic_retail_orders(num_rows=300, seed=42, months=12)
    df_b = generate_synthetic_retail_orders(num_rows=300, seed=42, months=12)
    cleaned = clean_retail_data(df_a)

    # Assert
    assert len(df_a) == 300
    assert df_a.equals(df_b)
    assert 0 < len(cleaned) < len(df_a)
    with pytest.raises(ValueError, match="num_rows"):
        generate_synthetic_retail_orders(num_rows=0)
    with pytest.raises(ValueError, match="months"):
        generate_synthetic_retail_orders(num_rows=10, months=0)


def test_load_retail_data_missing_csv_fallback_and_csv_loading(tmp_path: Path) -> None:
    """Verify CSV loading, missing-CSV synthetic fallback, and strict mode error."""
    # Arrange
    missing = tmp_path / "missing_retail.csv"
    sample_csv = tmp_path / "sample_orders.csv"
    pd.DataFrame(
        [
            {
                "order_id": "6001",
                "product_code": "SKU50",
                "order_date": "2010-03-01",
                "quantity": 2,
                "unit_price": 15.0,
                "customer_id": 3001,
            }
        ]
    ).to_csv(sample_csv, index=False)

    # Act
    df_fallback, src_fallback = load_retail_data(
        missing, fallback_to_synthetic=True, synthetic_rows=120, seed=9
    )
    df_csv, src_csv = load_retail_data(sample_csv, fallback_to_synthetic=False)

    # Assert
    assert len(df_fallback) == 120
    assert src_fallback == "synthetic_fallback"
    assert len(df_csv) == 1
    assert src_csv == "csv:sample_orders.csv"
    with pytest.raises(FileNotFoundError):
        load_retail_data(missing, fallback_to_synthetic=False)


def test_orders_records_to_dataframe_rejects_empty_and_invalid() -> None:
    """Verify structured payload conversion checks non-empty and schema."""
    # Arrange & Act & Assert
    with pytest.raises(ValueError, match="cannot be empty"):
        orders_records_to_dataframe([])
    with pytest.raises(ValueError, match="Missing required order columns"):
        orders_records_to_dataframe([{"order_id": "1"}])
