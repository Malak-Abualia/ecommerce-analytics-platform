# Architecture

## System overview

```mermaid
flowchart TB
    subgraph Sources["Data Sources"]
        CSV[("Raw CSV files\ncustomers / products / orders")]
    end

    subgraph Orchestration["Airflow"]
        DAG["ecommerce_etl_pipeline DAG\n(daily @ 03:00)"]
    end

    subgraph App["Python Application (Clean Architecture)"]
        direction TB
        CLI["cli.py"]
        Container["container.py\n(DI composition root)"]
        Ingestion["IngestionService\n(application layer)"]
        Validation["ValidationService\n(application layer)"]
        Domain["Domain entities\n(Customer, Product, Order)"]
        Extractor["CsvDataExtractor\n(infrastructure)"]
        GE["GreatExpectationsValidator\n(infrastructure)"]
        Repos["SQLAlchemy Repositories\n(infrastructure)"]
    end

    subgraph DB["PostgreSQL"]
        RawSchema[("raw schema\ncustomers/products/orders")]
        OpsSchema[("ops schema\npipeline_runs")]
        StagingSchema[("staging schema\ndbt views")]
        MartsSchema[("marts schema\nfct/dim tables")]
    end

    subgraph Transform["dbt"]
        DbtRun["dbt run"]
        DbtTest["dbt test"]
    end

    subgraph Observability["Monitoring"]
        Prom["Prometheus"]
        Graf["Grafana"]
        Logs["Structured JSON logs"]
    end

    subgraph Consumption["Consumption"]
        Dash["Streamlit dashboard"]
    end

    CSV --> Extractor
    DAG --> CLI
    CLI --> Container
    Container --> Ingestion
    Ingestion --> Extractor
    Ingestion --> Validation
    Validation --> GE
    Ingestion --> Repos
    Repos --> RawSchema
    Repos --> OpsSchema
    DAG --> DbtRun --> StagingSchema
    DbtRun --> MartsSchema
    DAG --> DbtTest
    RawSchema --> StagingSchema
    Ingestion -.metrics.-> Prom
    Ingestion -.logs.-> Logs
    Prom --> Graf
    MartsSchema --> Dash
```

## Layering (Clean Architecture)

```
┌─────────────────────────────────────────────────────────────┐
│  Frameworks & Drivers                                        │
│  Airflow DAGs · CLI (click) · Docker · Streamlit             │
├─────────────────────────────────────────────────────────────┤
│  Infrastructure (adapters)                                    │
│  SQLAlchemy repos · CSV extractor · GE validator ·            │
│  Prometheus metrics · JSON logger · retry policy              │
├─────────────────────────────────────────────────────────────┤
│  Application (use cases)                                       │
│  IngestionService · ValidationService · port interfaces        │
├─────────────────────────────────────────────────────────────┤
│  Domain (entities & rules)                                      │
│  Customer · Product · Order · OrderLine · PipelineRun ·         │
│  domain exceptions                                               │
└─────────────────────────────────────────────────────────────┘
```

Dependencies point inward only: `domain` has zero imports from the other
three layers; `application` imports `domain` and defines abstract ports;
`infrastructure` implements those ports; `container.py` is the single
place that wires concrete infrastructure into application services
(Dependency Injection without a framework).

## Data flow

1. **Extract** — `CsvDataExtractor` reads `data/raw/*.csv` into pandas
   DataFrames. Wrapped in `with_retry` to absorb transient IO failures.
2. **Validate** — `GreatExpectationsValidator` checks each DataFrame
   against a declarative JSON suite (`great_expectations/expectations/`).
   A failed suite raises `DataQualityError`, which the DAG surfaces as a
   failed task rather than silently loading bad data.
3. **Load** — Domain entities are constructed from valid rows (invalid
   rows are counted and rejected, not silently dropped) and upserted into
   `raw.*` tables via `ON CONFLICT DO UPDATE`, making re-runs idempotent.
4. **Transform** — dbt reads `raw.*`, builds `staging.*` (typed/cleaned
   views) and `marts.*` (fact/dimension tables + a pre-aggregated daily
   sales mart), with dbt tests (`unique`, `not_null`, `accepted_values`,
   a custom singular test) acting as a second quality gate.
5. **Observe** — every ingestion run emits Prometheus counters/histograms
   (`etl_rows_loaded_total`, `etl_pipeline_run_duration_seconds`, etc.)
   and structured JSON logs, and records itself in `ops.pipeline_runs`
   for auditability.
6. **Consume** — the Streamlit dashboard and Grafana both read from the
   same `marts` schema / metrics endpoint the pipeline produces.

## Why these design choices

- **Repository Pattern** decouples domain/application code from
  SQLAlchemy specifics, and lets unit tests substitute in-memory fakes
  (`tests/unit/test_ingestion_service.py`) instead of hitting Postgres.
- **Dependency Injection via a plain composition root** (`container.py`)
  avoids pulling in a DI framework for a codebase this size, while still
  giving every consumer of a service a single, testable seam.
- **Idempotent upserts** rather than append-only inserts mean Airflow
  retries and manual backfills are safe by construction.
- **Two quality gates** (Great Expectations pre-load, dbt tests
  post-transform) catch different failure classes: GE catches bad *source*
  data before it lands anywhere; dbt tests catch bad *transformation*
  logic and referential issues after modeling.
