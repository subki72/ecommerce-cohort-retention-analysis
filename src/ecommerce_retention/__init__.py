"""E-commerce cohort retention analysis package."""

from __future__ import annotations

from src.ecommerce_retention.api import create_app
from src.ecommerce_retention.cohort import (
    CohortAnalysisResult,
    analyze_cohorts,
    build_cohort_counts,
    compute_retention_matrix,
)
from src.ecommerce_retention.config import (
    RetentionSettings,
    configure_logging,
    load_settings,
)
from src.ecommerce_retention.etl import (
    CleaningStats,
    clean_retail_data,
    clean_retail_data_with_stats,
    generate_synthetic_retail_orders,
    load_retail_data,
)
from src.ecommerce_retention.reporting import (
    format_summary_json,
    format_summary_markdown,
    render_cohort_heatmap,
)

__version__ = "1.0.0"

__all__ = [
    "CleaningStats",
    "CohortAnalysisResult",
    "RetentionSettings",
    "__version__",
    "analyze_cohorts",
    "build_cohort_counts",
    "clean_retail_data",
    "clean_retail_data_with_stats",
    "compute_retention_matrix",
    "configure_logging",
    "create_app",
    "format_summary_json",
    "format_summary_markdown",
    "generate_synthetic_retail_orders",
    "load_retail_data",
    "load_settings",
    "render_cohort_heatmap",
]
