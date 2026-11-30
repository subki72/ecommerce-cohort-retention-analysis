"""Offline FastAPI integration tests for health, summary, and analyze routes."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.ecommerce_retention import api as api_module
from src.ecommerce_retention.api import create_app
from src.ecommerce_retention.config import RetentionSettings


def test_health_endpoint_returns_service_metadata() -> None:
    """Verify GET /health returns status ok and environment details."""
    # Arrange
    settings = RetentionSettings(app_env="testing")
    client = TestClient(create_app(settings))

    # Act
    response = client.get("/health")

    # Assert
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["environment"] == "testing"
    assert body["version"] == "1.0.0"


def test_cohort_summary_endpoint_returns_offline_benchmark() -> None:
    """Verify GET /cohort/summary computes deterministic offline cohorts."""
    # Arrange
    client = TestClient(create_app())

    # Act
    response = client.get("/cohort/summary?rows=300&seed=42")

    # Assert
    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "synthetic"
    assert body["cleaning_stats"]["raw_rows"] == 300
    assert len(body["cohort_sizes"]) >= 6
    assert "1" in body["mom_avg_retention"]


def _mixed_api_orders() -> dict[str, list[dict[str, object]]]:
    """Build API payload mixing valid orders and dirty records."""
    return {
        "orders": [
            {
                "order_id": "5001",
                "product_code": "SKU01",
                "order_date": "2010-01-05",
                "quantity": 2,
                "unit_price": 15.0,
                "customer_id": 1001,
            },
            {
                "order_id": "5002",
                "product_code": "SKU02",
                "order_date": "2010-02-05",
                "quantity": 1,
                "unit_price": 20.0,
                "customer_id": "1001",
            },
            {
                "order_id": "5003",
                "product_code": "SKU03",
                "order_date": "2010-01-12",
                "quantity": 1,
                "unit_price": 10.0,
                "customer_id": 1002.0,
            },
            {
                "order_id": "C5004",
                "product_code": "SKU04",
                "order_date": "2010-01-15",
                "quantity": 1,
                "unit_price": 10.0,
                "customer_id": 1003,
            },
            {
                "order_id": "5005",
                "product_code": "TEST-99",
                "order_date": "2010-01-16",
                "quantity": 1,
                "unit_price": 10.0,
                "customer_id": 1004,
            },
            {
                "order_id": "5006",
                "product_code": "SKU05",
                "order_date": "2010-01-17",
                "quantity": 1,
                "unit_price": 0.0,
                "customer_id": 1005,
            },
        ]
    }


def test_analyze_endpoint_filters_dirty_orders_and_builds_cohorts() -> None:
    """Verify POST /analyze cleans noisy records and returns cohort retention."""
    # Arrange
    client = TestClient(create_app())
    payload = _mixed_api_orders()

    # Act
    response = client.post("/analyze", json=payload)

    # Assert
    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "api_payload"
    assert body["cleaning_stats"]["valid_rows"] == 3
    assert body["cleaning_stats"]["removed_rows"] == 3
    assert body["cohort_sizes"] == {"2010-01": 2}
    assert body["retention_matrix"]["2010-01"]["2"] == pytest.approx(0.5)


def test_analyze_endpoint_rejects_empty_or_all_invalid_orders() -> None:
    """Verify POST /analyze returns 422 when empty or zero valid orders remain."""
    # Arrange
    client = TestClient(create_app())
    all_dirty = {
        "orders": [
            {
                "order_id": "C999",
                "product_code": "TEST",
                "order_date": "bad-date",
                "quantity": -1,
                "unit_price": 0.0,
                "customer_id": None,
            }
        ]
    }

    # Act
    res_empty = client.post("/analyze", json={"orders": []})
    res_dirty = client.post("/analyze", json=all_dirty)

    # Assert
    assert res_empty.status_code == 422
    assert res_dirty.status_code == 422
    assert "No valid retail orders" in res_dirty.json()["detail"]


def test_global_exception_handler_masks_unexpected_failures(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify global error handler returns safe HTTP 500 without stack leaks."""

    # Arrange
    def _raise_boom(*_args: object, **_kwargs: object) -> dict[str, object]:
        raise RuntimeError("sensitive internal detail should not leak")

    monkeypatch.setattr(api_module, "_analyze_payload", _raise_boom)
    client = TestClient(create_app(), raise_server_exceptions=False)
    valid_payload = {
        "orders": [
            {
                "order_id": "7001",
                "product_code": "SKU1",
                "order_date": "2010-01-01",
                "quantity": 1,
                "unit_price": 5.0,
                "customer_id": 42,
            }
        ]
    }

    # Act
    response = client.post("/analyze", json=valid_payload)

    # Assert
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
