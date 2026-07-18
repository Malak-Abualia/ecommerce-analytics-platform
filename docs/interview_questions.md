# Interview Questions & Talking Points

Questions a Microsoft/Amazon/Databricks/Snowflake/Netflix data engineering
interviewer could reasonably ask about this repository, grouped by theme,
with the answer this project is designed to demonstrate.

## Architecture & design

**Q: Why Clean Architecture for a data pipeline instead of a simpler script?**
At >3 data sources or >1 orchestrator, untangled scripts become impossible
to unit test or reuse. Here, `domain/` has zero framework imports, so
business rules (order totals, entity validation) are tested in
microseconds with no DB. `application/` defines ports (`DataExtractor`,
`DataValidator`, repository interfaces) that `infrastructure/` implements.
Swapping CSV for S3/Kafka, or Postgres for Snowflake, means writing a new
adapter — zero changes to `IngestionService` or its tests.

**Q: Walk me through what happens when `ecommerce_etl_pipeline` runs.**
Airflow triggers three parallel-then-sequential `PythonOperator` tasks
(customers/products run in parallel, orders waits on both because of the
FK), each calling `Container.from_env().ingestion_service.ingest_X()`.
That service extracts via `CsvDataExtractor` (retried via `tenacity`),
validates via a Great Expectations suite (raises `DataQualityError` on
failure), maps valid rows to domain entities, and upserts them through a
SQLAlchemy repository. Then `dbt run`/`dbt test` build and test the
staging/marts layers on top of what was just loaded.

**Q: Where would this break at 100x the data volume?**
Pandas `read_csv` and row-by-row DataFrame iteration in
`_rows_to_orders`/`_row_to_customer` would become the bottleneck first.
At scale I'd replace the CSV extractor with a chunked/streaming reader
(or move extraction to Spark/dbt's own ingestion), vectorize the
DataFrame -> entity mapping, and consider bulk `COPY` instead of ORM
upserts for the raw load. The interfaces (`DataExtractor`, repository
ports) don't need to change — only their implementations.

## Data quality & testing

**Q: Why two separate validation layers (Great Expectations and dbt tests)?**
They catch different failure classes. GE validates *source* data before
anything is written to `raw` — bad emails, negative prices, out-of-range
quantities never enter the warehouse. dbt tests (`unique`, `not_null`,
`accepted_values`, plus the custom `assert_positive_order_amounts.sql`)
validate the *transformation* and referential integrity of staging/marts
— e.g. would catch a join fan-out or a broken FK that GE, running on raw
input, could never see.

**Q: How do you decide what goes in a unit test vs. an integration test?**
Unit tests (`tests/unit/`) never touch a database — `test_ingestion_service.py`
substitutes in-memory fakes for every repository port, so the full
extract→validate→load orchestration, retry behavior, and rejection
counting are proven in isolation. Integration tests (`tests/integration/`)
spin up real Postgres (via `docker compose` locally, a GitHub Actions
services container in CI) and prove things fakes can't: real
`ON CONFLICT DO UPDATE` semantics, FK constraints, schema-qualified
tables.

**Q: The dataset has a row with `email = "not-an-email"` — walk me through
what happens to it.**
`CsvDataExtractor` reads it into the DataFrame unchanged. The GE
`customers_suite` includes an `expect_column_values_to_match_regex` check
on `email`; with `raise_on_failure=True` (the CLI/Airflow default) that
raises `DataQualityError` and fails the run rather than silently loading
bad data. In the integration test path we intentionally set
`raise_on_failure=False` to demonstrate row-level rejection instead:
`Customer.__post_init__` still raises `EntityValidationError` for that
row, `IngestionService._load_customers` catches it, increments
`rows_rejected`, and continues with the valid rows.

## Orchestration & reliability

**Q: Why retries at both the Airflow task level and inside `IngestionService`?**
Defense in depth against different failure scopes. `IngestionService`'s
`with_retry` wraps only the extraction call with a short exponential
backoff — appropriate for a flaky read of one file. Airflow's task-level
`retries=3` with `retry_exponential_backoff=True` covers the whole task
(including DB connectivity, GE evaluation, etc.) and is what actually
pages someone if it exhausts. If I only had one, a transient DB blip
mid-load with no task-level retry would fail the whole day's run instead
of self-healing.

**Q: How do you make sure re-running a failed Airflow task doesn't create
duplicate data?**
Every write is `INSERT ... ON CONFLICT (pk) DO UPDATE` (see
`SqlAlchemyCustomerRepository.add_many` etc.), so re-running is
idempotent by construction — a retried or manually cleared task produces
the same end state, not duplicate rows. This also makes backfills safe.

**Q: How would you add alerting for pipeline failures?**
`ecommerce_etl_pipeline`'s `on_failure_callback` is currently a structured
log line (`_log_failure`); in production I'd replace it with Airflow's
Slack/PagerDuty provider operators, and additionally alert off the
`etl_pipeline_up` Prometheus gauge via Alertmanager so failures are caught
even if Airflow's own callback path breaks.

## Database & modeling

**Q: Why does the Python app own `raw`/`ops` but dbt own `staging`/`marts`?**
Clear ownership boundary: whoever writes the data owns its schema
migrations. The Python app's SQLAlchemy models (`infrastructure/db/models.py`)
are the source of truth for `raw`/`ops` tables; dbt's `schema.yml` sources
declare a *contract* against those tables without owning them. dbt then
fully owns everything downstream, so a dbt model change never requires
touching Python code and vice versa.

**Q: Why upsert into `raw` instead of append-only/insert-only, given
`raw` is supposed to be an immutable landing zone?**
Trade-off made explicitly for this exercise: true append-only raw + SCD
history would need a `loaded_at`/`batch_id` and dedup logic in staging.
Upserting keeps the demo simple and correct for idempotent reruns; the
"Future Improvements" section documents moving to insert-only raw with
staging-layer deduplication (`ROW_NUMBER() OVER (PARTITION BY id ORDER BY
loaded_at DESC)`) as the production-grade next step.

**Q: Why is `mart_daily_sales` pre-aggregated instead of just querying `fct_orders`?**
Dashboards/BI tools re-run the same "revenue over time" query constantly;
pre-aggregating at daily grain in dbt means that query is a fast scan of
a few hundred rows instead of the full order-line fact table, and it's
exactly the kind of materialization decision that separates a working
prototype from a mart designed for actual query patterns.

## Testing DI / architecture trade-offs

**Q: You didn't use a DI framework (e.g. `dependency-injector`) — why?**
At this codebase's size, a single `Container` dataclass with
`cached_property`-backed lazy construction gives 90% of the benefit
(single composition root, easy test substitution, no premature
construction of expensive resources like the DB engine) with none of the
framework's learning curve or magic. I'd reconsider if the object graph
grew multi-environment (dev/staging/prod containers with different
bindings) or needed scoped/request-level lifetimes.

**Q: How would you test that `container.py` wires things correctly?**
It's largely proven indirectly: unit tests substitute fakes for every
port `IngestionService` depends on, so they don't exercise `Container` at
all; the integration tests build real repositories directly (not through
`Container`) against a live Postgres to prove the SQL semantics; and the
end-to-end integration test (`test_pipeline_end_to_end.py`) wires real
extractor + real GE validator + real repositories together manually,
which is the closest thing to testing the composition itself.

## Behavioral / trade-off framing

**Q: What would you cut if you had to ship this in half the time?**
Great Expectations integration first — a lighter hand-rolled Pandas
validation layer gets 80% of the safety with a fraction of the
dependency weight. I'd keep dbt tests, retries, and the repository
pattern, since those cost little extra time but prevent the most
expensive class of production incidents (silent data corruption, duplicate
loads on retry).
