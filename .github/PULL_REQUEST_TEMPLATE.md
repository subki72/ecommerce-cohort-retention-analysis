## Summary
Describe the behavioral change, cohort ETL improvement, or API update clearly.

## Verification Checklist
- [ ] `python -m ruff check src tests main.py`
- [ ] `python -m ruff format --check src tests main.py`
- [ ] `python -m flake8 --max-line-length=120 src tests main.py`
- [ ] `python -m mypy --explicit-package-bases src main.py --ignore-missing-imports`
- [ ] `python -m pytest tests/ -v --cov=src --cov-fail-under=75`
