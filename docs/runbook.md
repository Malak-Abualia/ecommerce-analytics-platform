# Operations Runbook

## Local quick start

```bash
cp .env.example .env
make seed-data          # generate data/raw/*.csv
make up                 # start postgres, airflow, dashboard, prometheus, grafana
make airflow-init       # first-time only: migrate Airflow DB + create admin user
```

Then:
- Airflow UI: http://localhost:8080 (admin/admin) — trigger `ecommerce_etl_pipeline`
- Dashboard: http://localhost:8501
- Grafana: http://localhost:3000 (admin/admin)
- Prometheus: http://localhost:9090

## Common failure modes

| Symptom                                   | Likely cause                                      | Response                                                                 |
|--------------------------------------------|----------------------------------------------------|---------------------------------------------------------------------------|
| `ingest_*` task fails with `DataQualityError` | Source data violates a GE expectation suite       | Check `great_expectations/expectations/*.json`; inspect the failing rows in the source file; do not relax the suite without a data-quality review. |
| `ingestion.unexpected_failure` in logs      | Unhandled exception (bad connection, schema drift) | Check `ops.pipeline_runs.error_message` for the failed run; check Postgres connectivity. |
| dbt test failures                           | Transformation logic bug or referential integrity issue | Run `make dbt-test` locally; inspect `dbt/ecommerce_dbt/target/run_results.json`. |
| Airflow task retries then fails permanently | Transient issue outlasted retry budget (3 attempts, exponential backoff) | Check `PIPELINE_UP` metric / Grafana; manually clear the task in Airflow after root-causing. |
| Dashboard shows "Could not read from the warehouse" | `dbt run` hasn't populated `marts.*` yet | Run `make dbt-run` after the ingestion tasks succeed. |

## Idempotency & backfills

All loads are upserts (`INSERT ... ON CONFLICT DO UPDATE`), so re-running
any Airflow task or the CLI directly (`ecommerce-etl run-pipeline --dataset orders`)
is always safe — it will not create duplicate rows.

## Alerting hooks

`ecommerce_etl_pipeline`'s `on_failure_callback` currently logs a structured
alert. Wire this to Slack/PagerDuty via Airflow's provider packages
(`apache-airflow-providers-slack`, `apache-airflow-providers-pagerduty`)
by replacing `_log_failure` in `pipelines/airflow/dags/ecommerce_etl_dag.py`.
