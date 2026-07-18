.DEFAULT_GOAL := help
PYTHON := python3
VENV := .venv
COMPOSE := docker compose

.PHONY: help venv install install-dev lint format type-check test test-unit test-integration \
        coverage up down logs restart ps build clean dbt-run dbt-test dbt-docs ge-checkpoint \
        seed-data airflow-init pre-commit ci

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

venv: ## Create local virtualenv
	$(PYTHON) -m venv $(VENV)
	@echo "Run: source $(VENV)/bin/activate"

install: ## Install runtime dependencies
	pip install -e .

install-dev: ## Install runtime + dev dependencies
	pip install -e ".[dev,dashboard]"

lint: ## Run ruff lint checks
	ruff check src tests

format: ## Auto-format code with ruff
	ruff format src tests
	ruff check --fix src tests

type-check: ## Run mypy static type checking
	mypy src

test-unit: ## Run unit tests only
	pytest tests/unit -m unit -v

test-integration: ## Run integration tests (requires running Postgres)
	pytest tests/integration -m integration -v

test: ## Run full test suite with coverage
	pytest --cov-report=html

coverage: test ## Run tests and open HTML coverage report
	@echo "Coverage report at htmlcov/index.html"

up: ## Start full stack (Postgres, Airflow, dashboard, monitoring)
	$(COMPOSE) up -d --build

down: ## Stop and remove all containers
	$(COMPOSE) down

logs: ## Tail logs from all services
	$(COMPOSE) logs -f

restart: down up ## Restart the full stack

ps: ## List running services
	$(COMPOSE) ps

build: ## Rebuild all Docker images
	$(COMPOSE) build --no-cache

clean: ## Remove caches, coverage, build artifacts
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	rm -rf .mypy_cache .ruff_cache .pytest_cache htmlcov .coverage coverage.xml build dist *.egg-info

seed-data: ## Generate fresh sample dataset
	$(PYTHON) scripts/generate_sample_data.py

dbt-run: ## Run dbt models against the warehouse
	cd dbt/ecommerce_dbt && dbt run

dbt-test: ## Run dbt data tests
	cd dbt/ecommerce_dbt && dbt test

dbt-docs: ## Generate and serve dbt docs
	cd dbt/ecommerce_dbt && dbt docs generate && dbt docs serve

ge-checkpoint: ## Run Great Expectations validation checkpoint
	$(PYTHON) -m ecommerce_analytics.cli validate

airflow-init: ## Initialize Airflow metadata DB and admin user
	$(COMPOSE) run --rm airflow-webserver airflow db migrate
	$(COMPOSE) run --rm airflow-webserver airflow users create \
		--username admin --password admin --firstname Admin \
		--lastname User --role Admin --email admin@example.com

ci: lint type-check test-unit ## Run the same checks as CI locally
