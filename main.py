"""Command-line entrypoint for offline cohort analysis and API server."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

import uvicorn

from src.ecommerce_retention.cohort import analyze_cohorts
from src.ecommerce_retention.config import (
    RetentionSettings,
    configure_logging,
    load_settings,
)
from src.ecommerce_retention.etl import clean_retail_data_with_stats, load_retail_data
from src.ecommerce_retention.reporting import (
    format_summary_json,
    format_summary_markdown,
    render_cohort_heatmap,
)

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    """Create CLI argument parser for health, offline demo, and API server modes."""
    parser = argparse.ArgumentParser(
        description="E-Commerce Cohort Retention Analysis CLI",
    )
    parser.add_argument("--health", action="store_true", help="Run offline health check and exit.")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run offline cohort retention pipeline demo.",
    )
    parser.add_argument(
        "--synthetic",
        action="store_true",
        help="Force deterministic offline synthetic retail dataset.",
    )
    parser.add_argument("--csv", type=Path, default=None, help="Optional retail CSV file path.")
    parser.add_argument("--rows", type=int, default=None, help="Synthetic row count override.")
    parser.add_argument("--seed", type=int, default=None, help="Synthetic random seed override.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Optional output directory for generated chart artifact.",
    )
    parser.add_argument(
        "--output-chart",
        type=Path,
        default=None,
        help="Optional PNG output path for dual-panel heatmap.",
    )
    parser.add_argument(
        "--output-json", type=Path, default=None, help="Optional JSON summary path."
    )
    parser.add_argument(
        "--output-md", type=Path, default=None, help="Optional Markdown summary path."
    )
    parser.add_argument("--serve", action="store_true", help="Start FastAPI service with Uvicorn.")
    parser.add_argument("--host", type=str, default=None, help="Override API bind host.")
    parser.add_argument("--port", type=int, default=None, help="Override API bind port.")
    return parser


def run_health_check(settings: RetentionSettings) -> int:
    """Emit JSON readiness status and verify configuration settings."""
    payload = {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.app_env,
        "synthetic_rows": settings.synthetic_rows,
        "output_dir": settings.output_dir,
    }
    logger.info("CLI health check passed for %s", settings.app_name)
    print(json.dumps(payload, indent=2))
    return 0


def _write_optional_outputs(
    args: argparse.Namespace,
    summary_json: dict[str, object],
    summary_md: str,
) -> None:
    """Persist optional JSON and Markdown summary files when requested."""
    if args.output_json is not None:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(json.dumps(summary_json, indent=2) + "\n", encoding="utf-8")
        logger.info("Wrote JSON summary to %s", args.output_json)
    if args.output_md is not None:
        args.output_md.parent.mkdir(parents=True, exist_ok=True)
        args.output_md.write_text(summary_md, encoding="utf-8")
        logger.info("Wrote Markdown summary to %s", args.output_md)


def run_demo(args: argparse.Namespace, settings: RetentionSettings) -> int:
    """Execute end-to-end ETL, cohort calculation, and optional chart export."""
    rows = args.rows if args.rows is not None else settings.synthetic_rows
    seed = args.seed if args.seed is not None else settings.synthetic_seed
    csv_target = None if args.synthetic else (args.csv or settings.default_csv_path)

    raw_df, source = load_retail_data(
        csv_target,
        fallback_to_synthetic=True,
        synthetic_rows=rows,
        seed=seed,
    )
    clean_df, stats = clean_retail_data_with_stats(raw_df)
    if clean_df.empty:
        logger.error("No valid orders remained after ETL cleaning from %s", source)
        return 1

    analysis = analyze_cohorts(clean_df)
    summary_json = format_summary_json(analysis, cleaning_stats=stats, source=source)
    summary_md = format_summary_markdown(analysis, cleaning_stats=stats, source=source)

    output_dir = args.output_dir or Path(settings.output_dir)
    chart_path = args.output_chart or (output_dir / "cohort_retention_heatmap.png")
    render_cohort_heatmap(analysis.cohort_counts, analysis.retention_matrix, chart_path)
    _write_optional_outputs(args, summary_json, summary_md)

    logger.info(
        "Demo finished: source=%s cohorts=%d valid_rows=%d chart=%s",
        source,
        len(analysis.cohort_sizes),
        stats.valid_rows,
        chart_path,
    )
    print(summary_md)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint supporting health, offline demo, and API serving."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        settings = load_settings()
    except ValueError as exc:
        logging.basicConfig(level=logging.ERROR, format="%(levelname)s: %(message)s")
        logger.error("Configuration validation failed: %s", exc)
        return 2

    configure_logging(settings.log_level)

    if args.health:
        return run_health_check(settings)
    if args.serve:
        host = args.host or settings.api_host
        port = args.port or settings.api_port
        logger.info("Starting FastAPI server on %s:%d", host, port)
        uvicorn.run("src.ecommerce_retention.api:app", host=host, port=port, reload=False)
        return 0
    return run_demo(args, settings)


if __name__ == "__main__":
    sys.exit(main())
