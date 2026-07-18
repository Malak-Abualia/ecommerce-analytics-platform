"""Airflow DAG: e-commerce ELT pipeline.

Orchestrates: extract+validate+load (Python/Great Expectations, via the
application layer) for customers/products/orders, followed by dbt
build to materialize staging and mart models, followed by a dbt test
gate. Each ingestion task calls straight into ``Container`` /
``IngestionService`` so business logic lives in one place and is exercised
identically whether triggered from Airflow, the CLI, or a test.

Design notes:
  * Task-level retries + exponential backoff handle transient DB/network
    blips; the retry logic *inside* ``IngestionService`` handles retryable
    extraction errors, so this is defense in depth, not duplication.
  * ``on_failure_callback`` pushes a structured log entry; wire this to
    PagerDuty/Slack in production via Airflow's alerting providers.
  * dbt runs via ``BashOperator`` against the same Postgres instance,
    reading from the `raw` schema this DAG populates and writing to
    `staging`/`marts`.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from airflow.models.dag import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator
from airflow.utils.task_group import TaskGroup

DBT_PROJECT_DIR = "/opt/dbt/ecommerce_dbt"
DBT_PROFILES_DIR = "/opt/dbt/ecommerce_dbt"

default_args = {
    "owner": "data-engineering",
    "depends_on_past": False,
    "email_on_failure": True,
    "email_on_retry": False,
    "retries": 3,
    "retry_delay": timedelta(minutes=2),
    "retry_exponential_backoff": True,
    "max_retry_delay": timedelta(minutes=15),
}


def _ingest(dataset: str) -> None:
    # Imported lazily so the DAG file parses fast even if the app package
    # briefly fails to import during a deploy (Airflow parses this file
    # every ~30s; a slow/broken top-level import would degrade scheduler
    # performance for every DAG, not just this one).
    from ecommerce_analytics.container import Container

    container = Container.from_env()
    container.bootstrap_observability()
    service = container.ingestion_service
    run = getattr(service, f"ingest_{dataset}")()
    if run.status != "success":
        raise RuntimeError(f"Ingestion of {dataset} finished with status={run.status}: {run.error_message}")


def _log_failure(context: dict) -> None:
    ti = context["task_instance"]
    print(f"[ALERT] Task {ti.task_id} in DAG {ti.dag_id} failed on {context['execution_date']}")


with DAG(
    dag_id="ecommerce_etl_pipeline",
    description="Extract, validate, load, and transform e-commerce data",
    default_args=default_args,
    schedule="0 3 * * *",  # daily at 03:00
    start_date=datetime(2024, 1, 1),
    catchup=False,
    max_active_runs=1,
    tags=["etl", "ecommerce", "production"],
    on_failure_callback=_log_failure,
) as dag:
    with TaskGroup(group_id="ingest_raw") as ingest_group:
        ingest_customers = PythonOperator(
            task_id="ingest_customers",
            python_callable=_ingest,
            op_kwargs={"dataset": "customers"},
        )
        ingest_products = PythonOperator(
            task_id="ingest_products",
            python_callable=_ingest,
            op_kwargs={"dataset": "products"},
        )
        ingest_orders = PythonOperator(
            task_id="ingest_orders",
            python_callable=_ingest,
            op_kwargs={"dataset": "orders"},
        )
        # Orders reference customers/products via FK, so those must land first.
        [ingest_customers, ingest_products] >> ingest_orders

    dbt_deps = BashOperator(
        task_id="dbt_deps",
        bash_command=f"cd {DBT_PROJECT_DIR} && dbt deps --profiles-dir {DBT_PROFILES_DIR}",
    )

    dbt_run = BashOperator(
        task_id="dbt_run",
        bash_command=f"cd {DBT_PROJECT_DIR} && dbt run --profiles-dir {DBT_PROFILES_DIR}",
    )

    dbt_test = BashOperator(
        task_id="dbt_test",
        bash_command=f"cd {DBT_PROJECT_DIR} && dbt test --profiles-dir {DBT_PROFILES_DIR}",
    )

    ingest_group >> dbt_deps >> dbt_run >> dbt_test
