"""ETL ingestion, synthetic retail data generation, and order cleaning utilities."""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

REQUIRED_ORDER_COLUMNS: tuple[str, ...] = (
    "order_id",
    "product_code",
    "order_date",
    "quantity",
    "customer_id",
)
BASE_START_DATE = dt.date(2010, 1, 1)
NOISE_TEMPLATE_COUNT = 5

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CleaningStats:
    """Summary counters produced by retail ETL cleaning."""

    raw_rows: int
    valid_rows: int
    removed_rows: int
    removed_invalid_dates: int
    removed_missing_customer_id: int
    removed_cancelled_orders: int
    removed_test_items: int
    removed_non_positive_qty_or_price: int


def _validate_columns(df: pd.DataFrame) -> None:
    """Ensure all mandatory retail order columns exist on the input DataFrame."""
    missing = [col for col in REQUIRED_ORDER_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required order columns: {missing}")


def _build_noisy_retail_rows(count: int) -> list[dict[str, Any]]:
    """Build deterministic dirty retail rows to exercise ETL filtering rules."""
    if count <= 0:
        return []
    templates: list[dict[str, Any]] = [
        {
            "order_id": "C599901",
            "product_code": "SKU101",
            "order_date": "2010-03-10",
            "quantity": 2,
            "unit_price": 14.5,
            "customer_id": 10001,
        },
        {
            "order_id": "599902",
            "product_code": "TEST-SKU-01",
            "order_date": "2010-04-11",
            "quantity": 1,
            "unit_price": 9.0,
            "customer_id": 10002,
        },
        {
            "order_id": "599903",
            "product_code": "SKU102",
            "order_date": "2010-05-12",
            "quantity": -3,
            "unit_price": 12.0,
            "customer_id": 10003,
        },
        {
            "order_id": "599904",
            "product_code": "SKU103",
            "order_date": "2010-06-14",
            "quantity": 2,
            "unit_price": 0.0,
            "customer_id": 10004,
        },
        {
            "order_id": "599905",
            "product_code": "SKU104",
            "order_date": "not-a-date",
            "quantity": 2,
            "unit_price": 8.0,
            "customer_id": "invalid_id",
        },
    ]
    rows: list[dict[str, Any]] = []
    for idx in range(count):
        base = dict(templates[idx % len(templates)])
        if base["order_id"].startswith("C"):
            base["order_id"] = f"C599{idx:03d}"
        else:
            base["order_id"] = f"599{idx:03d}"
        rows.append(base)
    return rows


def _make_order_record(
    rng: np.random.Generator,
    order_seq: int,
    month_offset: int,
    customer_id: int,
) -> dict[str, Any]:
    """Create a single valid synthetic retail order row."""
    day_offset = int(rng.integers(0, 27))
    order_ts = pd.Timestamp(BASE_START_DATE) + pd.DateOffset(
        months=month_offset,
        days=day_offset,
    )
    return {
        "order_id": f"{500000 + order_seq}",
        "product_code": f"SKU{int(rng.integers(100, 999))}",
        "order_date": order_ts.strftime("%Y-%m-%d"),
        "quantity": int(rng.integers(1, 15)),
        "unit_price": round(float(rng.uniform(2.5, 65.0)), 2),
        "customer_id": customer_id,
    }


def _allocate_monthly_cohorts(months: int, clean_target: int) -> list[int]:
    """Allocate declining cohort sizes across months within clean_target budget."""
    weights = np.linspace(1.0, 0.14, months)
    avg_orders_per_customer = 2.8
    total_customers = max(months, int(clean_target / avg_orders_per_customer))
    raw_sizes = np.maximum(
        1, np.round(weights / weights.sum() * total_customers).astype(int)
    )
    while int(raw_sizes.sum()) > clean_target:
        largest_idx = int(np.argmax(raw_sizes))
        if raw_sizes[largest_idx] <= 1:
            break
        raw_sizes[largest_idx] -= 1
    return [int(val) for val in raw_sizes]


def _sample_repeat_orders(
    rng: np.random.Generator,
    cohort_customers: list[tuple[int, int]],
    months: int,
    start_seq: int,
    max_repeats: int,
) -> list[dict[str, Any]]:
    """Generate repeat retention purchases across subsequent months."""
    repeats: list[dict[str, Any]] = []
    seq = start_seq
    for customer_id, start_month in cohort_customers:
        for m_idx in range(start_month + 1, months):
            if rng.random() < 0.35:
                repeats.append(_make_order_record(rng, seq, m_idx, customer_id))
                seq += 1
    if len(repeats) > max_repeats:
        selected = rng.choice(len(repeats), size=max_repeats, replace=False)
        return [repeats[int(i)] for i in sorted(selected)]

    while len(repeats) < max_repeats and cohort_customers:
        cid, start_month = cohort_customers[int(rng.integers(0, len(cohort_customers)))]
        m_idx = int(rng.integers(start_month, months))
        repeats.append(_make_order_record(rng, seq, m_idx, cid))
        seq += 1
    return repeats


def generate_synthetic_retail_orders(
    num_rows: int = 2400,
    seed: int = 42,
    months: int = 12,
) -> pd.DataFrame:
    """Generate a deterministic offline retail dataset with cohort decay and dirty rows.

    Args:
        num_rows: Total number of raw rows to generate (must be >= 1).
        seed: Random seed controlling reproducible acquisition and retention curves.
        months: Number of cohort acquisition months to simulate (must be >= 1).

    Returns:
        DataFrame with ``order_id``, ``product_code``, ``order_date``, ``quantity``,
        ``unit_price``, and ``customer_id`` columns.

    Raises:
        ValueError: If ``num_rows`` or ``months`` is not positive.
    """
    if num_rows <= 0:
        raise ValueError(f"num_rows must be positive, got {num_rows}.")
    if months <= 0:
        raise ValueError(f"months must be positive, got {months}.")

    rng = np.random.default_rng(seed)
    noise_count = (
        max(NOISE_TEMPLATE_COUNT, int(num_rows * 0.08)) if num_rows >= 25 else 0
    )
    noise_count = min(noise_count, max(0, num_rows - months))
    clean_target = num_rows - noise_count

    cohort_sizes = _allocate_monthly_cohorts(months, clean_target)
    cohort_customers: list[tuple[int, int]] = []
    initial_orders: list[dict[str, Any]] = []
    next_cid = 10000

    for m_idx, size in enumerate(cohort_sizes):
        for _ in range(size):
            if len(initial_orders) >= clean_target:
                break
            cohort_customers.append((next_cid, m_idx))
            initial_orders.append(
                _make_order_record(rng, len(initial_orders), m_idx, next_cid)
            )
            next_cid += 1

    repeat_budget = max(0, clean_target - len(initial_orders))
    repeat_orders = _sample_repeat_orders(
        rng,
        cohort_customers,
        months,
        len(initial_orders),
        repeat_budget,
    )
    all_rows = initial_orders + repeat_orders + _build_noisy_retail_rows(noise_count)
    perm = rng.permutation(len(all_rows))
    ordered_rows = [all_rows[int(idx)] for idx in perm]

    logger.info(
        "Generated %d synthetic retail rows (clean_target=%d, noise=%d, seed=%d)",
        len(ordered_rows),
        clean_target,
        noise_count,
        seed,
    )
    return pd.DataFrame(ordered_rows)


def load_retail_data(
    csv_path: str | Path | None = None,
    *,
    fallback_to_synthetic: bool = True,
    synthetic_rows: int = 2400,
    seed: int = 42,
) -> tuple[pd.DataFrame, str]:
    """Load retail orders from CSV with safe offline synthetic fallback.

    Args:
        csv_path: Optional path to raw retail CSV file.
        fallback_to_synthetic: Whether to generate synthetic data when CSV is absent.
        synthetic_rows: Row count for generated fallback data.
        seed: Random seed for generated fallback data.

    Returns:
        Tuple of ``(raw_dataframe, source_label)``.

    Raises:
        FileNotFoundError: If CSV is missing and ``fallback_to_synthetic`` is False.
        ValueError: If CSV file cannot be parsed into valid tabular data.
    """
    if csv_path is None:
        return generate_synthetic_retail_orders(
            num_rows=synthetic_rows, seed=seed
        ), "synthetic"

    resolved = Path(csv_path)
    if resolved.is_file():
        try:
            df = pd.read_csv(resolved, header=0)
        except (OSError, pd.errors.EmptyDataError, pd.errors.ParserError) as exc:
            raise ValueError(
                f"Failed to parse retail CSV at {resolved}: {exc}"
            ) from exc
        logger.info("Loaded %d rows from CSV: %s", len(df), resolved)
        return df, f"csv:{resolved.name}"

    if not fallback_to_synthetic:
        raise FileNotFoundError(f"Retail dataset not found at {resolved}")

    logger.warning(
        "CSV dataset not found at %s; falling back to offline synthetic retail data.",
        resolved,
    )
    df_synth = generate_synthetic_retail_orders(num_rows=synthetic_rows, seed=seed)
    return df_synth, "synthetic_fallback"


def orders_records_to_dataframe(records: Sequence[Mapping[str, Any]]) -> pd.DataFrame:
    """Convert structured API order mappings into a validated DataFrame.

    Args:
        records: Non-empty sequence of order row dictionaries.

    Returns:
        DataFrame ready for ETL cleaning.

    Raises:
        ValueError: If ``records`` is empty or lacks mandatory columns.
    """
    if not records:
        raise ValueError("Order records payload cannot be empty.")
    df = pd.DataFrame([dict(item) for item in records])
    _validate_columns(df)
    return df


def clean_retail_data_with_stats(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, CleaningStats]:
    """Clean raw retail order records and emit granular removal counters.

    Args:
        df: Raw order DataFrame containing ``REQUIRED_ORDER_COLUMNS``.

    Returns:
        Tuple of ``(cleaned_dataframe, cleaning_stats)``.

    Raises:
        ValueError: If mandatory columns are missing from ``df``.
    """
    _validate_columns(df)
    raw_rows = len(df)
    if df.empty:
        empty_stats = CleaningStats(0, 0, 0, 0, 0, 0, 0, 0)
        return df.copy(), empty_stats

    df_clean = df.copy()
    df_clean["order_date"] = pd.to_datetime(df_clean["order_date"], errors="coerce")
    valid_dates = df_clean["order_date"].notna()
    removed_dates = int((~valid_dates).sum())
    df_clean = df_clean[valid_dates]

    numeric_ids = pd.to_numeric(df_clean["customer_id"], errors="coerce")
    valid_ids = numeric_ids.notna() & np.isfinite(numeric_ids)
    removed_ids = int((~valid_ids).sum())
    df_clean = df_clean[valid_ids].copy()
    df_clean["customer_id"] = numeric_ids[valid_ids].astype(int).astype(str)

    non_cancelled = ~df_clean["order_id"].astype(
        str
    ).str.strip().str.upper().str.startswith("C")
    removed_cancelled = int((~non_cancelled).sum())
    df_clean = df_clean[non_cancelled]

    non_test = ~df_clean["product_code"].astype(str).str.upper().str.contains(
        "TEST", na=False
    )
    removed_test = int((~non_test).sum())
    df_clean = df_clean[non_test]

    df_clean["quantity"] = pd.to_numeric(df_clean["quantity"], errors="coerce")
    valid_mask = df_clean["quantity"].fillna(0) > 0
    if "unit_price" in df_clean.columns:
        df_clean["unit_price"] = pd.to_numeric(df_clean["unit_price"], errors="coerce")
        valid_mask = valid_mask & (df_clean["unit_price"].fillna(0) > 0)

    removed_qty_price = int((~valid_mask).sum())
    df_clean = df_clean[valid_mask].reset_index(drop=True)

    valid_rows = len(df_clean)
    stats = CleaningStats(
        raw_rows=raw_rows,
        valid_rows=valid_rows,
        removed_rows=raw_rows - valid_rows,
        removed_invalid_dates=removed_dates,
        removed_missing_customer_id=removed_ids,
        removed_cancelled_orders=removed_cancelled,
        removed_test_items=removed_test,
        removed_non_positive_qty_or_price=removed_qty_price,
    )
    logger.info(
        "Cleaned retail orders: raw=%d valid=%d removed=%d",
        raw_rows,
        valid_rows,
        stats.removed_rows,
    )
    return df_clean, stats


def clean_retail_data(df: pd.DataFrame) -> pd.DataFrame:
    """Clean raw retail order DataFrame and return only valid records."""
    df_clean, _ = clean_retail_data_with_stats(df)
    return df_clean
