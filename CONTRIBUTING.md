# Contributing

Contributions to `ecommerce-cohort-retention-analysis` are welcome.

## Development Workflow

1. Create a focused feature or fix branch from `main`.
2. Ensure all code follows repository style (`ruff`, `flake8`, `mypy`) and preserves backward compatibility with `Retention_Analysis.ipynb`.
3. Add offline unit or API tests under `tests/` maintaining at least 75% source coverage.
4. Verify all checks locally before opening a PR:

```bash
python -m ruff check src tests main.py
python -m ruff format --check src tests main.py
python -m flake8 --max-line-length=120 src tests main.py
python -m mypy --explicit-package-bases src main.py --ignore-missing-imports
python -m pytest tests/ -v --cov=src --cov-fail-under=75
```
