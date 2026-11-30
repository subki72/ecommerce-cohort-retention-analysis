"""Configuration and logging utilities for e-commerce cohort retention analysis."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass

from dotenv import load_dotenv

VALID_LOG_LEVELS: frozenset[str] = frozenset(
    {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
)
DEFAULT_CORS_ORIGINS: tuple[str, ...] = (
    "http://localhost:3000",
    "http://127.0.0.1:8000",
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RetentionSettings:
    """Typed application settings loaded from environment variables."""

    app_name: str = "ecommerce-cohort-retention-analysis"
    app_env: str = "development"
    log_level: str = "INFO"
    default_csv_path: str = "Online Retail Data.csv"
    synthetic_rows: int = 2400
    synthetic_seed: int = 42
    output_dir: str = "artifacts"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: tuple[str, ...] = DEFAULT_CORS_ORIGINS
    max_orders_per_request: int = 50000
    request_timeout_seconds: int = 30


def _parse_positive_int(env_key: str, default: int, *, allow_zero: bool = False) -> int:
    """Parse and validate an integer environment variable."""
    raw = os.getenv(env_key)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw.strip())
    except ValueError as exc:
        raise ValueError(
            f"Environment variable {env_key} must be an integer, got {raw!r}."
        ) from exc

    min_allowed = 0 if allow_zero else 1
    if value < min_allowed:
        raise ValueError(
            f"Environment variable {env_key} must be >= {min_allowed}, got {value}."
        )
    return value


def _parse_cors_origins(raw: str | None) -> tuple[str, ...]:
    """Parse comma-separated CORS origins with safe fallback."""
    if raw is None or not raw.strip():
        return DEFAULT_CORS_ORIGINS
    origins = tuple(origin.strip() for origin in raw.split(",") if origin.strip())
    return origins or DEFAULT_CORS_ORIGINS


def load_settings(*, load_env_file: bool = True) -> RetentionSettings:
    """Load and validate RetentionSettings from environment variables.

    Args:
        load_env_file: Whether to load variables from a local `.env` file if present.

    Returns:
        Validated immutable `RetentionSettings` instance.

    Raises:
        ValueError: If numeric or log-level environment variables are invalid.
    """
    if load_env_file:
        load_dotenv(override=False)

    log_level = os.getenv("LOG_LEVEL", "INFO").strip().upper()
    if log_level not in VALID_LOG_LEVELS:
        raise ValueError(
            f"LOG_LEVEL must be one of {sorted(VALID_LOG_LEVELS)}, got {log_level!r}."
        )

    return RetentionSettings(
        app_env=os.getenv("RETENTION_APP_ENV", "development").strip() or "development",
        log_level=log_level,
        default_csv_path=os.getenv(
            "RETENTION_CSV_PATH", "Online Retail Data.csv"
        ).strip()
        or "Online Retail Data.csv",
        synthetic_rows=_parse_positive_int("RETENTION_SYNTHETIC_ROWS", 2400),
        synthetic_seed=_parse_positive_int(
            "RETENTION_SYNTHETIC_SEED", 42, allow_zero=True
        ),
        output_dir=os.getenv("RETENTION_OUTPUT_DIR", "artifacts").strip()
        or "artifacts",
        api_host=os.getenv("API_HOST", "0.0.0.0").strip() or "0.0.0.0",
        api_port=_parse_positive_int("API_PORT", 8000),
        cors_origins=_parse_cors_origins(os.getenv("CORS_ORIGINS")),
        max_orders_per_request=_parse_positive_int("MAX_ORDERS_PER_REQUEST", 50000),
        request_timeout_seconds=_parse_positive_int("REQUEST_TIMEOUT_SECONDS", 30),
    )


def configure_logging(level: str = "INFO") -> logging.Logger:
    """Configure structured application logging without duplicate handlers.

    Args:
        level: Logging threshold name (e.g. ``INFO``, ``DEBUG``).

    Returns:
        Package root logger instance.
    """
    normalized = level.strip().upper()
    if normalized not in VALID_LOG_LEVELS:
        normalized = "INFO"

    root_logger = logging.getLogger()
    numeric_level = getattr(logging, normalized, logging.INFO)
    if not root_logger.handlers:
        logging.basicConfig(
            level=numeric_level,
            format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        )
    else:
        root_logger.setLevel(numeric_level)

    pkg_logger = logging.getLogger("ecommerce_retention")
    pkg_logger.setLevel(numeric_level)
    logger.debug("Configured structured logging at level %s", normalized)
    return pkg_logger
