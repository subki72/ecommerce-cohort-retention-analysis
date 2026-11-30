# ADR-001: Dual-Mode Cohort ETL Pipeline and Offline Fallback Architecture

- **Status:** Accepted
- **Date:** 2026-11-30

## Context

The exploratory notebook `Retention_Analysis.ipynb` silently aborted when `Online Retail Data.csv` was absent on disk, omitted `unit_price > 0` filtering, and lacked testable module boundaries, type safety, and HTTP serving interfaces.

## Decision

1. Preserve and patch `Retention_Analysis.ipynb` directly (safe date/ID coercion, `unit_price > 0` filtering, deterministic offline retail fallback).
2. Extract cohesive modules under `src/ecommerce_retention/` (`etl.py`, `cohort.py`, `reporting.py`, `config.py`, `api.py`) backed by CLI `main.py`.
3. Expose `/health`, `/cohort/summary`, and `/analyze` via FastAPI with strict Pydantic v2 validation and zero network dependencies during tests or default execution.

## Consequences

- Automated tests, CLI demos, and Docker health checks succeed deterministically in air-gapped CI environments.
- Notebook storytelling remains aligned with production ETL semantics.
