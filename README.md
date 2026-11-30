# E-Commerce User Retention Analysis (Cohort Method + FastAPI)

[![CI Pipeline](https://github.com/subki72/ecommerce-cohort-retention-analysis/actions/workflows/ci.yml/badge.svg)](https://github.com/subki72/ecommerce-cohort-retention-analysis/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115.6-009688)
![License](https://img.shields.io/badge/License-MIT-green)

## Project Overview

This repository upgrades exploratory e-commerce cohort retention analytics into a **Dual-Mode Production Architecture**: preserving and patching `Retention_Analysis.ipynb` while adding a modular ETL + cohort retention Python package (`src/ecommerce_retention/`), a CLI runner (`main.py`), a FastAPI service (`/health`, `/cohort/summary`, `/analyze`), offline test suites, hardened Docker packaging, and automated CI/CD.

## Stage 1 Fixes & Hardening

1. **Security Hygiene (`.gitignore`):** Added explicit `.env`, `.env.*`, key file, cache, and build artifact exclusions.
2. **Offline Resilience:** Added deterministic synthetic online-retail dataset generation so both `Retention_Analysis.ipynb` and `main.py --demo` operate reliably when `Online Retail Data.csv` is absent.
3. **ETL Data Quality Guards:** Coerced malformed dates and numeric `customer_id` strings safely, filtered cancelled invoices (`C...`), excluded `TEST` product codes, and enforced both `quantity > 0` and `unit_price > 0`.
4. **Vectorized Cohort Engine & API:** Exposed reusable cohort counts, normalized retention percentages (`0.0–1.0`), Month-12 loyalty diagnostics, and headless Seaborn heatmap rendering.

## Repository Structure

```text
ecommerce-cohort-retention-analysis/
├── .github/workflows/         # CI lint/mypy/pytest/docker/trivy + release automation
├── docs/                      # Operational runbook and ADRs
├── src/ecommerce_retention/
│   ├── config.py              # Typed runtime settings & leveled logging
│   ├── etl.py                 # Synthetic retail generator, CSV loader & cleaning rules
│   ├── cohort.py              # Vectorized cohort matrix & retention diagnosis
│   ├── reporting.py           # Agg-backend dual heatmap & JSON/Markdown exporters
│   └── api.py                 # FastAPI service (/health, /cohort/summary, /analyze)
├── tests/                     # 5 offline unit, API, CLI & notebook test suites
├── main.py                    # CLI entrypoint (--health, --demo, --serve)
├── Retention_Analysis.ipynb   # Patched exploratory cohort notebook
├── Dockerfile                 # Multi-stage python:3.11-slim non-root container
└── requirements.txt           # 100% pinned Python 3.11+ dependencies
```

## Quickstart

### 1. Local Setup

```bash
git clone https://github.com/subki72/ecommerce-cohort-retention-analysis.git
cd ecommerce-cohort-retention-analysis
python -m venv .venv
# Linux/macOS: source .venv/bin/activate | Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. CLI Execution

```bash
python main.py --health
python main.py --demo --synthetic
```

### 3. FastAPI Microservice

```bash
python main.py --serve --host 127.0.0.1 --port 8000
```

- `GET /health` — Service readiness and synthetic configuration probe
- `GET /cohort/summary` — Offline synthetic cohort retention benchmark
- `POST /analyze` — Clean and analyze custom transaction payloads (`RetailOrderInput[]`)

### 4. Docker Deployment

```bash
docker build -t ecommerce-cohort-retention:local .
docker run --rm -p 8000:8000 ecommerce-cohort-retention:local
```

## Quality Gates & Verification

```bash
python -m ruff check src tests main.py
python -m ruff format --check src tests main.py
python -m flake8 --max-line-length=120 src tests main.py
python -m mypy --explicit-package-bases src main.py --ignore-missing-imports
python -m pytest tests/ -v --cov=src --cov-report=term-missing --cov-fail-under=75
```

## Documentation & Governance

- [Operational Runbook](docs/runbook.md)
- [ADR-001: Cohort ETL Pipeline Architecture](docs/adr/001-cohort-etl-pipeline.md)
- [Security Policy](SECURITY.md) | [Contributing Guide](CONTRIBUTING.md) | [Changelog](CHANGELOG.md)

---

**Author:** Muhammad Syafii Assubki | **License:** [MIT](LICENSE)
