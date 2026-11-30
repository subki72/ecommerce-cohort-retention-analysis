"""FastAPI service exposing cohort retention analysis and health endpoints."""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from src.ecommerce_retention.cohort import analyze_cohorts
from src.ecommerce_retention.config import (
    RetentionSettings,
    configure_logging,
    load_settings,
)
from src.ecommerce_retention.etl import (
    clean_retail_data_with_stats,
    generate_synthetic_retail_orders,
    orders_records_to_dataframe,
)
from src.ecommerce_retention.reporting import format_summary_json

API_VERSION = "1.0.0"

logger = logging.getLogger(__name__)


class RetailOrderInput(BaseModel):
    """Pydantic schema for a single retail transaction record."""

    order_id: str = Field(..., min_length=1, max_length=64)
    product_code: str = Field(..., min_length=1, max_length=64)
    order_date: str = Field(..., min_length=1, max_length=64)
    quantity: float
    customer_id: str | int | float | None = None
    unit_price: float | None = Field(default=1.0)


class AnalyzeOrdersRequest(BaseModel):
    """Request body containing raw retail orders to clean and analyze."""

    orders: list[RetailOrderInput] = Field(..., min_length=1, max_length=50000)


class HealthResponse(BaseModel):
    """Service liveness and environment metadata."""

    status: str
    service: str
    version: str
    environment: str


class CohortAnalysisResponse(BaseModel):
    """Structured cohort retention output returned by analysis endpoints."""

    source: str
    cleaning_stats: dict[str, int]
    cohort_sizes: dict[str, int]
    mom_avg_retention: dict[str, float]
    latest_month_retention: float | None
    month_12_retention: float | None
    acquisition_trend: str
    retention_health: str
    summary_notes: list[str]
    retention_matrix: dict[str, dict[str, float | None]]


@lru_cache(maxsize=16)
def _run_cached_synthetic_summary(rows: int, seed: int) -> dict[str, Any]:
    """Run and cache deterministic offline synthetic cohort summary."""
    raw_df = generate_synthetic_retail_orders(num_rows=rows, seed=seed)
    clean_df, stats = clean_retail_data_with_stats(raw_df)
    analysis = analyze_cohorts(clean_df)
    return format_summary_json(analysis, cleaning_stats=stats, source="synthetic")


def _analyze_payload(payload: AnalyzeOrdersRequest, max_orders: int) -> dict[str, Any]:
    """Validate batch size, clean records, and compute cohort retention summary."""
    if len(payload.orders) > max_orders:
        raise HTTPException(
            status_code=422,
            detail=f"Order batch size exceeds configured limit ({max_orders}).",
        )
    raw_records = [item.model_dump() for item in payload.orders]
    raw_df = orders_records_to_dataframe(raw_records)
    clean_df, stats = clean_retail_data_with_stats(raw_df)
    if clean_df.empty:
        raise HTTPException(
            status_code=422,
            detail="No valid retail orders remained after ETL cleaning.",
        )
    analysis = analyze_cohorts(clean_df)
    return format_summary_json(analysis, cleaning_stats=stats, source="api_payload")


def _register_routes(app: FastAPI, settings: RetentionSettings) -> None:
    """Attach health, summary, and analysis routes to the FastAPI application."""

    @app.get("/health", response_model=HealthResponse)
    def health_check() -> HealthResponse:
        """Return service readiness metadata."""
        logger.info("Health probe served for env=%s", settings.app_env)
        return HealthResponse(
            status="ok",
            service=settings.app_name,
            version=API_VERSION,
            environment=settings.app_env,
        )

    @app.get("/cohort/summary", response_model=CohortAnalysisResponse)
    def get_synthetic_summary(
        rows: int = Query(default=1200, ge=20, le=50000),
        seed: int = Query(default=42, ge=0),
    ) -> dict[str, Any]:
        """Compute cohort summary using deterministic offline synthetic data."""
        logger.info("Serving synthetic cohort summary (rows=%d, seed=%d)", rows, seed)
        return _run_cached_synthetic_summary(rows, seed)

    @app.post("/analyze", response_model=CohortAnalysisResponse)
    def analyze_orders(payload: AnalyzeOrdersRequest) -> dict[str, Any]:
        """Clean submitted retail orders and compute cohort retention metrics."""
        logger.info("Analyzing %d submitted retail orders", len(payload.orders))
        return _analyze_payload(payload, settings.max_orders_per_request)


def create_app(settings: RetentionSettings | None = None) -> FastAPI:
    """Construct configured FastAPI application with CORS and error boundaries."""
    active_settings = settings or load_settings(load_env_file=False)
    configure_logging(active_settings.log_level)

    application = FastAPI(
        title="E-Commerce Cohort Retention API",
        version=API_VERSION,
        description="Production API for retail ETL cleaning and cohort retention analytics.",
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(active_settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        """Catch unexpected server exceptions without leaking internal stack traces."""
        logger.exception("Unhandled error while serving %s: %s", request.url.path, exc)
        return JSONResponse(
            status_code=500, content={"detail": "Internal server error"}
        )

    _register_routes(application, active_settings)
    return application


app = create_app()
