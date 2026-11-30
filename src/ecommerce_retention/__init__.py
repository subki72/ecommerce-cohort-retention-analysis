"""E-commerce cohort retention analysis package."""

from __future__ import annotations

from src.ecommerce_retention.config import (
    RetentionSettings,
    configure_logging,
    load_settings,
)

__version__ = "1.0.0"

__all__ = [
    "RetentionSettings",
    "__version__",
    "configure_logging",
    "load_settings",
]
