"""Headless dual-panel heatmap rendering and structured summary formatters."""

from __future__ import annotations

import logging
from dataclasses import asdict
from pathlib import Path
from typing import Any

import matplotlib.colors as mcolors
import pandas as pd
import seaborn as sns
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from src.ecommerce_retention.cohort import CohortAnalysisResult
from src.ecommerce_retention.etl import CleaningStats

HEATMAP_DPI = 150
RETENTION_VMAX = 0.5

logger = logging.getLogger(__name__)


def _draw_heatmap_panels(
    fig: Figure,
    cohort_size_df: pd.DataFrame,
    retention_matrix: pd.DataFrame,
) -> None:
    """Populate left acquisition volume and right retention heatmap axes."""
    white_cmap = mcolors.ListedColormap(["white"])
    axes = fig.subplots(1, 2, gridspec_kw={"width_ratios": [1, 10]})
    sns.heatmap(
        cohort_size_df,
        annot=True,
        cbar=False,
        fmt="g",
        cmap=white_cmap,
        ax=axes[0],
    )
    axes[0].set_title("Cohort Size (Acquisition)", fontsize=12)
    axes[0].set(xlabel="User Count", ylabel="Cohort Month", xticklabels=[])

    sns.heatmap(
        retention_matrix,
        annot=True,
        fmt=".0%",
        cmap="RdYlGn",
        vmin=0.0,
        vmax=RETENTION_VMAX,
        ax=axes[1],
    )
    axes[1].set_title("User Retention Rates (Month on Month)", fontsize=14)
    axes[1].set(xlabel="Cohort Index (Month Number)", ylabel="")
    axes[1].set_yticks([])


def render_cohort_heatmap(
    cohort_counts: pd.DataFrame,
    retention_matrix: pd.DataFrame,
    output_path: str | Path,
) -> Path:
    """Render a headless dual-panel acquisition and retention heatmap PNG.

    Args:
        cohort_counts: Raw cohort count matrix.
        retention_matrix: Normalized retention rate matrix (0.0-1.0).
        output_path: Destination PNG file path.

    Returns:
        Resolved ``Path`` to the saved PNG chart.

    Raises:
        ValueError: If ``cohort_counts`` or ``retention_matrix`` is empty.
    """
    if cohort_counts.empty or retention_matrix.empty:
        raise ValueError("Cannot render cohort heatmap for empty cohort data.")

    dest = Path(output_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    baseline = (
        cohort_counts[1] if 1 in cohort_counts.columns else cohort_counts.iloc[:, 0]
    )
    cohort_size_df = pd.DataFrame(
        {"Users": baseline.fillna(0).astype(int).values},
        index=retention_matrix.index,
    )

    fig = Figure(figsize=(16, 8))
    FigureCanvasAgg(fig)
    try:
        _draw_heatmap_panels(fig, cohort_size_df, retention_matrix)
        fig.tight_layout()
        fig.savefig(dest, dpi=HEATMAP_DPI, bbox_inches="tight")
    finally:
        fig.clf()

    logger.info("Saved dual-panel cohort heatmap to %s", dest)
    return dest


def serialize_retention_matrix(
    retention_matrix: pd.DataFrame,
) -> dict[str, dict[str, float | None]]:
    """Convert retention DataFrame into JSON-safe nested dictionaries without NaNs."""
    if retention_matrix.empty:
        return {}
    serialized: dict[str, dict[str, float | None]] = {}
    for cohort_label, row in retention_matrix.iterrows():
        serialized[str(cohort_label)] = {
            str(col): None if pd.isna(val) else round(float(val), 4)
            for col, val in row.items()
        }
    return serialized


def format_summary_json(
    analysis: CohortAnalysisResult,
    cleaning_stats: CleaningStats | None = None,
    source: str = "unknown",
) -> dict[str, Any]:
    """Build a JSON-serializable summary payload from cohort analysis results."""
    stats_dict = asdict(cleaning_stats) if cleaning_stats is not None else {}
    return {
        "source": source,
        "cleaning_stats": stats_dict,
        "cohort_sizes": analysis.cohort_sizes,
        "mom_avg_retention": {str(k): v for k, v in analysis.mom_avg_retention.items()},
        "latest_month_retention": analysis.latest_month_retention,
        "month_12_retention": analysis.month_12_retention,
        "acquisition_trend": analysis.acquisition_trend,
        "retention_health": analysis.retention_health,
        "summary_notes": analysis.summary_notes,
        "retention_matrix": serialize_retention_matrix(analysis.retention_matrix),
    }


def _format_etl_section(cleaning_stats: CleaningStats) -> list[str]:
    """Format ETL cleaning statistics section lines for Markdown output."""
    breakdown = (
        f"(dates={cleaning_stats.removed_invalid_dates}, "
        f"ids={cleaning_stats.removed_missing_customer_id}, "
        f"cancelled={cleaning_stats.removed_cancelled_orders}, "
        f"test={cleaning_stats.removed_test_items}, "
        f"non_positive={cleaning_stats.removed_non_positive_qty_or_price})"
    )
    return [
        "## ETL Summary",
        f"- Raw rows: **{cleaning_stats.raw_rows}**",
        f"- Valid rows: **{cleaning_stats.valid_rows}**",
        f"- Removed rows: **{cleaning_stats.removed_rows}** {breakdown}",
        "",
    ]


def format_summary_markdown(
    analysis: CohortAnalysisResult,
    cleaning_stats: CleaningStats | None = None,
    source: str = "unknown",
) -> str:
    """Render cohort analysis diagnostics and KPIs as structured Markdown."""
    lines: list[str] = [
        "# E-Commerce Cohort Retention Summary",
        f"- **Data Source**: `{source}`",
        f"- **Acquisition Trend**: `{analysis.acquisition_trend}`",
        f"- **Retention Health**: `{analysis.retention_health}`",
        "",
    ]
    if cleaning_stats is not None:
        lines.extend(_format_etl_section(cleaning_stats))

    lines.extend(["## Cohort Sizes", "| Cohort Month | Acquired Users |", "|---|---:|"])
    for month, count in analysis.cohort_sizes.items():
        lines.append(f"| {month} | {count} |")

    lines.extend(
        [
            "",
            "## Month-over-Month Average Retention",
            "| Cohort Index | Avg Retention |",
            "|---|---:|",
        ]
    )
    for idx, rate in analysis.mom_avg_retention.items():
        lines.append(f"| Month {idx} | {rate:.1%} |")

    lines.extend(["", "## Executive Insights"])
    lines.extend(f"- {note}" for note in analysis.summary_notes)
    return "\n".join(lines) + "\n"
