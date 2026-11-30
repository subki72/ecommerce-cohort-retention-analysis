# Changelog

All notable changes to this project will be documented in this file.

## [1.0.0] - 2026-11-30

### Added
- Production modular Python package `src/ecommerce_retention/` (`config`, `etl`, `cohort`, `reporting`, `api`) and CLI `main.py`.
- FastAPI microservice exposing `GET /health`, `GET /cohort/summary`, and `POST /analyze` with Pydantic v2 validation and global exception boundaries.
- Offline synthetic retail order generator supporting deterministic local runs and testing without external CSV files.
- 5 automated offline Pytest suites (`test_etl.py`, `test_cohort.py`, `test_reporting.py`, `test_api.py`, `test_cli_and_notebook.py`).
- Multi-stage non-root `Dockerfile`, `docker-compose.yml`, `Makefile`, GitHub Actions CI/Release pipelines, Dependabot, and governance documentation.

### Fixed
- Hardened `.gitignore` with explicit `.env` and secret key exclusions.
- Patched `Retention_Analysis.ipynb` to handle missing `Online Retail Data.csv` gracefully via deterministic offline fallback, filter invalid `unit_price <= 0` rows, and safely coerce malformed dates and customer IDs.
