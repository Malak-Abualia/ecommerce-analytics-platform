"""Use case: extract -> validate -> transform -> load, for a single dataset.

This is the application-layer orchestrator invoked by both the CLI and the
Airflow DAG's PythonOperator tasks. It depends only on abstractions
(``DataExtractor``, ``ValidationService``, repository interfaces), so it can
be unit tested with in-memory fakes and swapped onto different
infrastructure without modification -- the point of Clean Architecture.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from decimal import Decimal

import pandas as pd

from ecommerce_analytics.application.interfaces.data_source import DataExtractor
from ecommerce_analytics.application.services.validation_service import ValidationService
from ecommerce_analytics.domain.entities import (
    Customer,
    Order,
    OrderLine,
    OrderStatus,
    PipelineRun,
    Product,
)
from ecommerce_analytics.domain.exceptions import DataQualityError, ExtractionError
from ecommerce_analytics.domain.repositories import (
    CustomerRepository,
    OrderRepository,
    PipelineRunRepository,
    ProductRepository,
)
from ecommerce_analytics.infrastructure.logging.logger import get_logger
from ecommerce_analytics.infrastructure.metrics.prometheus_metrics import (
    PIPELINE_RUN_DURATION,
    ROWS_LOADED,
    ROWS_REJECTED,
)
from ecommerce_analytics.infrastructure.retry.retry_policy import with_retry

logger = get_logger(__name__)


def _row_to_customer(row: pd.Series) -> Customer:
    return Customer(
        customer_id=str(row["customer_id"]),
        email=str(row["email"]),
        full_name=str(row["full_name"]),
        country=str(row["country"]),
        signup_date=pd.to_datetime(row["signup_date"]).to_pydatetime(),
    )


def _row_to_product(row: pd.Series) -> Product:
    return Product(
        product_id=str(row["product_id"]),
        sku=str(row["sku"]),
        name=str(row["name"]),
        category=str(row["category"]),
        unit_price=Decimal(str(row["unit_price"])),
    )


def _rows_to_orders(df: pd.DataFrame) -> list[Order]:
    orders: list[Order] = []
    for order_id, group in df.groupby("order_id"):
        first = group.iloc[0]
        lines = tuple(
            OrderLine(
                product_id=str(r["product_id"]),
                quantity=int(r["quantity"]),
                unit_price=Decimal(str(r["unit_price"])),
            )
            for _, r in group.iterrows()
        )
        orders.append(
            Order(
                order_id=str(order_id),
                customer_id=str(first["customer_id"]),
                order_date=pd.to_datetime(first["order_date"]).to_pydatetime(),
                status=OrderStatus(str(first["status"])),
                lines=lines,
            )
        )
    return orders


class IngestionService:
    """Runs a full extract -> validate -> load cycle for one logical dataset."""

    def __init__(
        self,
        extractor: DataExtractor,
        validation_service: ValidationService,
        customer_repo: CustomerRepository,
        product_repo: ProductRepository,
        order_repo: OrderRepository,
        run_repo: PipelineRunRepository,
        *,
        max_retries: int = 3,
        retry_backoff_seconds: float = 2.0,
    ) -> None:
        self._extractor = extractor
        self._validation_service = validation_service
        self._customer_repo = customer_repo
        self._product_repo = product_repo
        self._order_repo = order_repo
        self._run_repo = run_repo
        self._max_retries = max_retries
        self._retry_backoff_seconds = retry_backoff_seconds

    def ingest_customers(self) -> PipelineRun:
        return self._run_dataset("customers", self._load_customers)

    def ingest_products(self) -> PipelineRun:
        return self._run_dataset("products", self._load_products)

    def ingest_orders(self) -> PipelineRun:
        return self._run_dataset("orders", self._load_orders)

    def _run_dataset(
        self, source_name: str, loader: Callable[[pd.DataFrame], tuple[int, int]]
    ) -> PipelineRun:
        run = PipelineRun(
            run_id=str(uuid.uuid4()),
            started_at=datetime.now(timezone.utc),
            source_name=source_name,
        )
        self._run_repo.start_run(run)
        logger.info("ingestion.start", extra={"source": source_name, "run_id": run.run_id})

        with PIPELINE_RUN_DURATION.labels(source=source_name).time():
            try:
                extract_fn = with_retry(
                    max_attempts=self._max_retries,
                    backoff_seconds=self._retry_backoff_seconds,
                    exceptions=(ExtractionError, ConnectionError, TimeoutError),
                )(self._extractor.extract)
                df = extract_fn(source_name)

                rows_extracted = len(df)
                rows_loaded, rows_rejected = loader(df)

                finished_run = PipelineRun(
                    run_id=run.run_id,
                    started_at=run.started_at,
                    source_name=source_name,
                    rows_extracted=rows_extracted,
                    rows_loaded=rows_loaded,
                    rows_rejected=rows_rejected,
                    finished_at=datetime.now(timezone.utc),
                    status="success",
                )
                ROWS_LOADED.labels(source=source_name).inc(rows_loaded)
                ROWS_REJECTED.labels(source=source_name).inc(rows_rejected)
                self._run_repo.complete_run(finished_run)
                logger.info(
                    "ingestion.success",
                    extra={
                        "source": source_name,
                        "run_id": run.run_id,
                        "rows_loaded": rows_loaded,
                        "rows_rejected": rows_rejected,
                    },
                )
                return finished_run
            except DataQualityError as exc:
                failed_run = PipelineRun(
                    run_id=run.run_id,
                    started_at=run.started_at,
                    source_name=source_name,
                    finished_at=datetime.now(timezone.utc),
                    status="failed",
                    error_message=str(exc),
                )
                self._run_repo.complete_run(failed_run)
                logger.error(
                    "ingestion.data_quality_failure",
                    extra={"source": source_name, "run_id": run.run_id, "error": str(exc)},
                )
                raise
            except Exception as exc:
                failed_run = PipelineRun(
                    run_id=run.run_id,
                    started_at=run.started_at,
                    source_name=source_name,
                    finished_at=datetime.now(timezone.utc),
                    status="failed",
                    error_message=str(exc),
                )
                self._run_repo.complete_run(failed_run)
                logger.exception(
                    "ingestion.unexpected_failure",
                    extra={"source": source_name, "run_id": run.run_id},
                )
                raise

    def _load_customers(self, df: pd.DataFrame) -> tuple[int, int]:
        self._validation_service.validate(df, suite_name="customers_suite")
        entities, rejected = [], 0
        for _, row in df.iterrows():
            try:
                entities.append(_row_to_customer(row))
            except Exception:
                rejected += 1
        return self._customer_repo.add_many(entities), rejected

    def _load_products(self, df: pd.DataFrame) -> tuple[int, int]:
        self._validation_service.validate(df, suite_name="products_suite")
        entities, rejected = [], 0
        for _, row in df.iterrows():
            try:
                entities.append(_row_to_product(row))
            except Exception:
                rejected += 1
        return self._product_repo.add_many(entities), rejected

    def _load_orders(self, df: pd.DataFrame) -> tuple[int, int]:
        self._validation_service.validate(df, suite_name="orders_suite")
        try:
            orders = _rows_to_orders(df)
            rejected = 0
        except Exception:
            orders, rejected = [], len(df["order_id"].unique())
        return self._order_repo.add_many(orders), rejected
