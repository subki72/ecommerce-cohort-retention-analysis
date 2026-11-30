"""Cohort matrix construction, retention calculations, and trend diagnosis."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd

STRONG_RETENTION_THRESHOLD = 0.30
MODERATE_RETENTION_THRESHOLD = 0.15
TREND_CHANGE_THRESHOLD = 0.15

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CohortAnalysisResult:
    """Structured cohort retention output and executive health diagnosis."""

    cohort_counts: pd.DataFrame
    retention_matrix: pd.DataFrame
    cohort_sizes: dict[str, int]
    mom_avg_retention: dict[int, float]
    latest_month_retention: float | None
    month_12_retention: float | None
    acquisition_trend: str
    retention_health: str
    summary_notes: list[str]


def _format_cohort_index_labels(index: pd.Index) -> list[str]:
    """Convert DatetimeIndex or raw cohort labels into YYYY-MM strings."""
    if isinstance(index, pd.DatetimeIndex):
        return [ts.strftime("%Y-%m") for ts in index]
    labels: list[str] = []
    for item in index:
        if hasattr(item, "strftime"):
            labels.append(item.strftime("%Y-%m"))
        else:
            labels.append(str(item)[:7])
    return labels


def build_cohort_counts(df_clean: pd.DataFrame) -> pd.DataFrame:
    """Build monthly acquisition cohort user-count matrix from cleaned orders.

    Args:
        df_clean: Cleaned retail orders containing ``order_date`` and ``customer_id``.

    Returns:
        Pivoted DataFrame indexed by cohort month with integer cohort index columns.

    Raises:
        ValueError: If ``order_date`` or ``customer_id`` column is absent.
    """
    missing = [
        col for col in ("order_date", "customer_id") if col not in df_clean.columns
    ]
    if missing:
        raise ValueError(f"Missing required cohort columns: {missing}")

    if df_clean.empty:
        logger.warning(
            "Received empty cleaned DataFrame; returning empty cohort matrix."
        )
        return pd.DataFrame()

    work = df_clean[["order_date", "customer_id"]].copy()
    work["order_date"] = pd.to_datetime(work["order_date"], errors="coerce")
    work = work.dropna(subset=["order_date", "customer_id"])
    if work.empty:
        return pd.DataFrame()

    work["invoice_month"] = work["order_date"].dt.to_period("M").dt.to_timestamp()
    work["cohort_month"] = work.groupby("customer_id")["invoice_month"].transform("min")

    year_diff = work["invoice_month"].dt.year - work["cohort_month"].dt.year
    month_diff = work["invoice_month"].dt.month - work["cohort_month"].dt.month
    work["cohort_index"] = (year_diff * 12) + month_diff + 1

    grouped = (
        work.groupby(["cohort_month", "cohort_index"])["customer_id"]
        .nunique()
        .reset_index()
    )
    cohort_counts = grouped.pivot(
        index="cohort_month",
        columns="cohort_index",
        values="customer_id",
    )
    cohort_counts = cohort_counts.sort_index().sort_index(axis=1)
    logger.info("Built cohort counts matrix with shape %s", cohort_counts.shape)
    return cohort_counts


def compute_retention_matrix(cohort_counts: pd.DataFrame) -> pd.DataFrame:
    """Normalize cohort counts into Month-over-Month retention rates (0.0-1.0).

    Guards against zero division when Month-1 baseline size equals zero.
    """
    if cohort_counts.empty:
        return pd.DataFrame()

    baseline = (
        cohort_counts[1] if 1 in cohort_counts.columns else cohort_counts.iloc[:, 0]
    )
    safe_baseline = baseline.astype(float).replace(0.0, np.nan)
    retention = cohort_counts.astype(float).divide(safe_baseline, axis=0)
    retention = retention.clip(lower=0.0, upper=1.0).round(4)
    retention.index = pd.Index(
        _format_cohort_index_labels(cohort_counts.index), name="cohort_month"
    )
    return retention


def _extract_cohort_sizes(cohort_counts: pd.DataFrame) -> dict[str, int]:
    """Map formatted cohort months to initial Month-1 acquisition counts."""
    if cohort_counts.empty:
        return {}
    baseline = (
        cohort_counts[1] if 1 in cohort_counts.columns else cohort_counts.iloc[:, 0]
    )
    labels = _format_cohort_index_labels(cohort_counts.index)
    return {
        label: int(0 if pd.isna(val) else val)
        for label, val in zip(labels, baseline.tolist(), strict=True)
    }


def _compute_mom_avg_retention(retention_matrix: pd.DataFrame) -> dict[int, float]:
    """Compute mean retention rate across cohorts for each cohort month index."""
    if retention_matrix.empty:
        return {}
    averages: dict[int, float] = {}
    for col in retention_matrix.columns:
        series = retention_matrix[col].dropna()
        if not series.empty:
            averages[int(col)] = round(float(series.mean()), 4)
    return averages


def _classify_acquisition_trend(cohort_sizes: dict[str, int]) -> str:
    """Classify acquisition volume trajectory from first half to second half."""
    values = list(cohort_sizes.values())
    if len(values) < 2:
        return "insufficient_data"
    mid = len(values) // 2
    first_half = float(np.mean(values[:mid]))
    second_half = float(np.mean(values[mid:]))
    if first_half <= 0:
        return "insufficient_data"
    delta_ratio = (second_half - first_half) / first_half
    if delta_ratio >= TREND_CHANGE_THRESHOLD:
        return "growing"
    if delta_ratio <= -TREND_CHANGE_THRESHOLD:
        return "declining"
    return "stable"


def _classify_retention_health(mom_avg: dict[int, float]) -> str:
    """Classify retention quality based on post-Month-1 cohort retention rates."""
    subsequent = [rate for idx, rate in mom_avg.items() if idx >= 2]
    if not subsequent:
        return "insufficient_data"
    steady_rate = float(np.mean(subsequent))
    if steady_rate >= STRONG_RETENTION_THRESHOLD:
        return "strong"
    if steady_rate >= MODERATE_RETENTION_THRESHOLD:
        return "moderate"
    return "weak"


def _build_summary_notes(
    cohort_sizes: dict[str, int],
    mom_avg: dict[int, float],
    acq_trend: str,
    ret_health: str,
) -> list[str]:
    """Generate concise executive diagnosis bullet points."""
    if not cohort_sizes:
        return ["No valid cohort transactions available for diagnostic summary."]
    months = list(cohort_sizes.keys())
    notes = [
        (
            f"Tracked {len(cohort_sizes)} cohorts ({months[0]} to {months[-1]}): "
            f"initial={cohort_sizes[months[0]]} users, latest={cohort_sizes[months[-1]]} users."
        ),
        f"Acquisition trend classified as '{acq_trend}'.",
        f"Retention health classified as '{ret_health}'.",
    ]
    if 12 in mom_avg:
        notes.append(f"Month-12 average retention rate: {mom_avg[12]:.1%}.")
    return notes


def analyze_cohorts(df_clean: pd.DataFrame) -> CohortAnalysisResult:
    """Run complete cohort count, retention matrix, and trend diagnosis pipeline."""
    cohort_counts = build_cohort_counts(df_clean)
    retention_matrix = compute_retention_matrix(cohort_counts)
    cohort_sizes = _extract_cohort_sizes(cohort_counts)
    mom_avg = _compute_mom_avg_retention(retention_matrix)

    subsequent_indices = sorted(idx for idx in mom_avg if idx >= 2)
    latest_ret = mom_avg[subsequent_indices[-1]] if subsequent_indices else None
    month_12_ret = mom_avg.get(12)
    acq_trend = _classify_acquisition_trend(cohort_sizes)
    ret_health = _classify_retention_health(mom_avg)
    notes = _build_summary_notes(cohort_sizes, mom_avg, acq_trend, ret_health)

    logger.info(
        "Cohort analysis complete: cohorts=%d acq_trend=%s ret_health=%s",
        len(cohort_sizes),
        acq_trend,
        ret_health,
    )
    return CohortAnalysisResult(
        cohort_counts=cohort_counts,
        retention_matrix=retention_matrix,
        cohort_sizes=cohort_sizes,
        mom_avg_retention=mom_avg,
        latest_month_retention=latest_ret,
        month_12_retention=month_12_ret,
        acquisition_trend=acq_trend,
        retention_health=ret_health,
        summary_notes=notes,
    )
