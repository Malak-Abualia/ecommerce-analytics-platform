"""Command-line entrypoint for the ETL pipeline.

Thin adapter over the application layer -- parses arguments, resolves the
``Container``, and delegates to ``IngestionService``. Used directly in
Docker's ``CMD``, invoked by Airflow's ``BashOperator``/``PythonOperator``,
and callable locally via ``python -m ecommerce_analytics.cli``.
"""

from __future__ import annotations

import sys

import click

from ecommerce_analytics.container import Container
from ecommerce_analytics.domain.exceptions import DataQualityError, DomainError
from ecommerce_analytics.infrastructure.logging.logger import get_logger

logger = get_logger(__name__)


@click.group()
def main() -> None:
    """ecommerce-analytics-platform ETL command-line interface."""


@main.command("run-pipeline")
@click.option(
    "--dataset",
    type=click.Choice(["customers", "products", "orders", "all"]),
    default="all",
    help="Which dataset to ingest.",
)
def run_pipeline(dataset: str) -> None:
    """Run the extract -> validate -> load pipeline for one or all datasets."""
    container = Container.from_env()
    container.bootstrap_observability()
    service = container.ingestion_service

    order = ["customers", "products", "orders"] if dataset == "all" else [dataset]
    exit_code = 0
    for name in order:
        try:
            method = getattr(service, f"ingest_{name}")
            run = method()
            click.echo(
                f"[{name}] status={run.status} loaded={run.rows_loaded} "
                f"rejected={run.rows_rejected}"
            )
        except DataQualityError as exc:
            logger.error("cli.data_quality_failure", extra={"dataset": name, "error": str(exc)})
            click.echo(f"[{name}] DATA QUALITY FAILURE: {exc}", err=True)
            exit_code = 1
        except DomainError as exc:
            logger.error("cli.domain_error", extra={"dataset": name, "error": str(exc)})
            click.echo(f"[{name}] ERROR: {exc}", err=True)
            exit_code = 1

    sys.exit(exit_code)


@main.command("validate")
@click.option("--dataset", type=click.Choice(["customers", "products", "orders"]), required=True)
def validate(dataset: str) -> None:
    """Run only the Great Expectations validation step for a dataset (no load)."""
    container = Container.from_env()
    container.bootstrap_observability()

    df = container.data_extractor.extract(dataset)
    result = container.validation_service.validate(df, suite_name=f"{dataset}_suite")
    click.echo(f"success={result.success} failed={result.failed_expectations}")
    sys.exit(0 if result.success else 1)


if __name__ == "__main__":
    main()
