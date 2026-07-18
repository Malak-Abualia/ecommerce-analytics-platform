# E-Commerce Analytics Platform

A production-shaped ELT platform demonstrating Clean Architecture, the
Repository Pattern, and Dependency Injection applied to a real data
engineering stack: **Airflow → Python (SQLAlchemy) → PostgreSQL → dbt**,
gated by **Great Expectations**, observed with **Prometheus/Grafana**,
and consumed through a **Streamlit** dashboard.

Everything runs locally via **Docker Compose** with one command, ships
with a reproducible **sample dataset**, and is fully covered by **unit
and integration tests** running in **GitHub Actions** CI (lint → type
check → unit tests → integration tests → dbt build → Docker build).

## Why this exists

Most portfolio ETL projects are a single script that reads a CSV and
writes a table. This one is built the way a data platform team would
actually structure it: business logic isolated from frameworks, ports and
adapters so infrastructure is swappable, idempotent writes so retries and
backfills are safe, two independent data-quality gates, and the
observability to know when something breaks in production.

## Architecture

See [`docs/architecture.md`](docs/architecture.md) for the full diagram
and rationale. Summary:

```
domain/          -> business entities & rules, zero framework imports
application/     -> use cases (IngestionService, ValidationService) + ports
infrastructure/  -> SQLAlchemy repos, CSV extractor, GE validator,
                    Prometheus metrics, JSON logging, retry policy
container.py     -> composition root (dependency injection, no framework)
```

Dependencies point inward only. Tests substitute in-memory fakes for
every port, so the full orchestration logic is unit-tested with zero IO.

## Stack

| Concern              | Tool                                   |
|-----------------------|------------------------------------------|
| Orchestration          | Apache Airflow (LocalExecutor)            |
| Transformation          | dbt (staging + marts, tests, custom test) |
| Data quality             | Great Expectations                          |
| Database                  | PostgreSQL 16                                |
| ORM / persistence           | SQLAlchemy 2.0 (Repository Pattern)           |
| Data wrangling                | pandas                                          |
| Config                           | pydantic-settings (env vars, `.env`)             |
| Retry logic                       | tenacity (exponential backoff + jitter)           |
| Metrics                             | prometheus-client + Grafana dashboard              |
| Logging                               | structured JSON logs                                 |
| Testing                                 | pytest (unit + integration, `pytest-cov`)             |
| Lint / types                              | ruff, mypy (strict)                                     |
| CI/CD                                       | GitHub Actions                                            |
| Containerization                              | Docker, Docker Compose                                      |
| Dashboard                                       | Streamlit + Plotly                                             |

## Repository layout

```
.
├── src/ecommerce_analytics/     # application source (Clean Architecture)
│   ├── domain/                  # entities, exceptions, repository interfaces
│   ├── application/             # use cases + ports
│   ├── infrastructure/          # SQLAlchemy, CSV, GE, logging, metrics, retry
│   ├── config/                  # pydantic-settings configuration
│   ├── container.py             # DI composition root
│   └── cli.py                   # entrypoint
├── pipelines/airflow/dags/      # Airflow DAG
├── dbt/ecommerce_dbt/           # dbt project (staging + marts)
├── great_expectations/          # declarative expectation suites
├── data/raw/                    # sample dataset (generated, reproducible)
├── dashboard/                   # Streamlit sample dashboard
├── monitoring/                  # Prometheus + Grafana provisioning
├── docker/                      # Dockerfiles (app, airflow, dashboard)
├── scripts/                     # data generation, schema bootstrap, wait-for-db
├── tests/{unit,integration}/    # pytest suites
├── docs/                        # architecture, data model, runbook, interview Q&A
├── docker-compose.yml
├── Makefile
└── pyproject.toml
```

## Quick start

```bash
git clone <this-repo> && cd ecommerce-analytics-platform
cp .env.example .env

make seed-data       # generate data/raw/{customers,products,orders}.csv
make up              # postgres, airflow, app, dashboard, prometheus, grafana
make airflow-init    # first run only: migrate Airflow metadata DB + admin user
```

Then open:

- **Airflow** — http://localhost:8080 (`admin`/`admin`) → trigger `ecommerce_etl_pipeline`
- **Dashboard** — http://localhost:8501
- **Grafana** — http://localhost:3000 (`admin`/`admin`)
- **Prometheus** — http://localhost:9090

Or run the pipeline without Airflow, directly against a local Postgres:

```bash
make venv && source .venv/bin/activate
make install-dev
python scripts/create_schema.py
python -m ecommerce_analytics.cli run-pipeline --dataset all
make dbt-run && make dbt-test
```

## Development

```bash
make install-dev     # editable install + dev/dashboard extras
make lint            # ruff check
make format          # ruff format + autofix
make type-check      # mypy --strict
make test-unit       # fast, no DB required
make test-integration  # requires a running Postgres (make up, or local install)
make ci              # lint + type-check + unit tests, same as CI's fast path
```

## Data quality gates

1. **Great Expectations** (`great_expectations/expectations/*.json`) validates
   every raw DataFrame before it's written — malformed emails, negative
   prices, and out-of-range quantities never reach the warehouse. A
   failing suite raises `DataQualityError` and fails the pipeline run.
2. **dbt tests** (`dbt/ecommerce_dbt/models/*/schema.yml` +
   `tests/assert_positive_order_amounts.sql`) validate the transformation
   layer — uniqueness, referential integrity, accepted status values, and
   a custom business rule (no non-cancelled order can have a non-positive
   line amount).

The sample dataset intentionally includes a couple of dirty rows (a
malformed email, a negative price) so you can see both gates catch real
problems the first time you run the pipeline.

## Observability

Every ingestion run emits:

- **Structured JSON logs** (`ecommerce_analytics.infrastructure.logging`) —
  one event per pipeline stage (`ingestion.start`, `validation.failed`, etc.)
- **Prometheus metrics** — `etl_rows_loaded_total`, `etl_rows_rejected_total`,
  `etl_data_quality_failures_total`, `etl_pipeline_run_duration_seconds`,
  `etl_pipeline_up`, scraped from `app:8000` and visualized in the
  provisioned Grafana dashboard (`monitoring/grafana/dashboards/pipeline_overview.json`)
- **Operational history** in `ops.pipeline_runs` — every run's status,
  row counts, and error message, queryable directly in Postgres

## Testing strategy

- `tests/unit/` — no IO. Domain entity invariants, retry/backoff
  behavior, and the full `IngestionService` orchestration logic tested
  against in-memory fakes for every port (extractor, validator,
  repositories).
- `tests/integration/` — real PostgreSQL (via `docker compose` or CI's
  services container). Proves upsert idempotency, FK/schema behavior, and
  a true end-to-end run of the sample dataset through the real
  extractor, real Great Expectations validator, and real repositories.

## CI/CD

`.github/workflows/ci.yml` runs on every push/PR: `ruff` lint + format
check → `mypy --strict` → unit tests with coverage → integration tests
against a Postgres service container → `dbt run`/`dbt test` → Docker
image builds for the app and dashboard.

## Documentation

- [`docs/architecture.md`](docs/architecture.md) — system diagram, layering, data flow, design rationale
- [`docs/data_model.md`](docs/data_model.md) — schema ownership, ER diagram, mart definitions
- [`docs/runbook.md`](docs/runbook.md) — local setup, failure modes, alerting hooks
- [`docs/interview_questions.md`](docs/interview_questions.md) — architecture/design/testing Q&A tied to this codebase

## Future improvements

- **Insert-only raw + staging dedup.** Currently `raw.*` is upserted
  directly for simplicity. A stricter lakehouse-style design would make
  `raw` truly append-only (with `loaded_at`/`batch_id`) and push
  deduplication (`ROW_NUMBER() OVER (PARTITION BY id ORDER BY loaded_at DESC)`)
  into the dbt staging layer, preserving full history of every load.
- **Streaming/CDC ingestion.** Swap `CsvDataExtractor` for a Kafka/Debezium
  consumer without touching `IngestionService` — the port is already
  source-agnostic.
- **Great Expectations Data Docs + Checkpoints** wired into the DAG for
  auto-published validation reports, instead of validating suites
  in-process.
- **dbt incremental models** for `fct_orders` once volume makes full
  rebuilds too slow.
- **Great Expectations / dbt test results shipped as Prometheus metrics**
  (currently only load counts and quality-gate pass/fail counters are
  exported; per-expectation granularity would help debugging).
- **Airflow SLAs + PagerDuty/Slack alerting** replacing the current
  log-based `on_failure_callback`.
- **Data contracts / schema registry** between the raw producer and dbt
  sources, so a raw schema change fails fast in CI instead of at dbt-run
  time.
- **Column-level lineage** (e.g. via dbt's exposures or OpenLineage) from
  raw source to dashboard.
- **Blue/green or canary dbt deployments** using dbt Cloud-style
  slim CI (`dbt run --select state:modified+`) for faster, safer PR
  validation on large projects.
- **Horizontal scaling** — move pandas-based extraction/transformation to
  Spark or DuckDB once source volume exceeds single-node memory.

## Interview questions

A curated set of architecture, data-quality, orchestration, and trade-off
questions this project is designed to answer sits in
[`docs/interview_questions.md`](docs/interview_questions.md) — useful for
interview prep on exactly the decisions made in this codebase.

## License

MIT — see [`LICENSE`](LICENSE).
