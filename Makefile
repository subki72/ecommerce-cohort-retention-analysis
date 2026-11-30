.PHONY: install lint format test health demo serve docker-build clean

PYTHON ?= python

install:
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -r requirements.txt

lint:
	$(PYTHON) -m ruff check src tests main.py
	$(PYTHON) -m ruff format --check src tests main.py
	$(PYTHON) -m flake8 --max-line-length=120 src tests main.py
	$(PYTHON) -m mypy --explicit-package-bases src main.py --ignore-missing-imports

format:
	$(PYTHON) -m ruff check --fix src tests main.py
	$(PYTHON) -m ruff format src tests main.py

test:
	$(PYTHON) -m pytest tests/ -v --cov=src --cov-report=term-missing --cov-fail-under=75

health:
	$(PYTHON) main.py --health

demo:
	$(PYTHON) main.py --demo --synthetic

serve:
	$(PYTHON) main.py --serve --host 0.0.0.0 --port 8000

docker-build:
	docker build -t ecommerce-cohort-retention:local .

clean:
	rm -rf __pycache__ .pytest_cache .ruff_cache .mypy_cache .coverage htmlcov artifacts
