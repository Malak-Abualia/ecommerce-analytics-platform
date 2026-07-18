"""Unit tests for IngestionService using in-memory fakes for every port.

This is the payoff of Clean Architecture / Dependency Inversion: the full
extract -> validate -> load orchestration (including retry and pipeline-run
bookkeeping) is tested with zero real IO -- no DB, no filesystem, no
Great Expectations, sub-millisecond runtime.
"""

from __future__ import annotations

from collections.abc import Iterable

import pandas as pd
import pytest

from ecommerce_analytics.application.interfaces.data_source import (
    DataExtractor,
    DataValidator,
    ValidationResult,
)
from ecommerce_analytics.application.services.ingestion_service import IngestionService
from ecommerce_analytics.application.services.validation_service import ValidationService
from ecommerce_analytics.domain.entities import Customer, Order, PipelineRun, Product
from ecommerce_analytics.domain.exceptions import ExtractionError
from ecommerce_analytics.domain.repositories import (
    CustomerRepository,
    OrderRepository,
    PipelineRunRepository,
    ProductRepository,
)

pytestmark = pytest.mark.unit


class InMemoryCustomerRepo(CustomerRepository):
    def __init__(self) -> None:
        self.store: dict[str, Customer] = {}

    def add_many(self, customers: Iterable[Customer]) -> int:
        n = 0
        for c in customers:
            self.store[c.customer_id] = c
            n += 1
        return n

    def get_by_id(self, customer_id: str) -> Customer | None:
        return self.store.get(customer_id)

    def list_all(self):
        return list(self.store.values())


class InMemoryProductRepo(ProductRepository):
    def __init__(self) -> None:
        self.store: dict[str, Product] = {}

    def add_many(self, products: Iterable[Product]) -> int:
        n = 0
        for p in products:
            self.store[p.product_id] = p
            n += 1
        return n

    def get_by_id(self, product_id: str) -> Product | None:
        return self.store.get(product_id)

    def list_all(self):
        return list(self.store.values())


class InMemoryOrderRepo(OrderRepository):
    def __init__(self) -> None:
        self.store: dict[str, Order] = {}

    def add_many(self, orders: Iterable[Order]) -> int:
        n = 0
        for o in orders:
            self.store[o.order_id] = o
            n += 1
        return n

    def get_by_id(self, order_id: str) -> Order | None:
        return self.store.get(order_id)

    def list_by_customer(self, customer_id: str):
        return [o for o in self.store.values() if o.customer_id == customer_id]

    def count(self) -> int:
        return len(self.store)


class InMemoryRunRepo(PipelineRunRepository):
    def __init__(self) -> None:
        self.runs: dict[str, PipelineRun] = {}

    def start_run(self, run: PipelineRun) -> None:
        self.runs[run.run_id] = run

    def complete_run(self, run: PipelineRun) -> None:
        self.runs[run.run_id] = run

    def get_recent_runs(self, limit: int = 20):
        return list(self.runs.values())[:limit]


class AlwaysValidValidator(DataValidator):
    def validate(self, df: pd.DataFrame, suite_name: str) -> ValidationResult:
        return ValidationResult(success=True, suite_name=suite_name)


class StaticExtractor(DataExtractor):
    def __init__(self, frames: dict[str, pd.DataFrame]) -> None:
        self._frames = frames

    def extract(self, source_name: str) -> pd.DataFrame:
        return self._frames[source_name]


class FlakyThenOkExtractor(DataExtractor):
    """Fails the first N calls, then returns real data -- exercises retry."""

    def __init__(self, frame: pd.DataFrame, fail_times: int) -> None:
        self._frame = frame
        self._fail_times = fail_times
        self._calls = 0

    def extract(self, source_name: str) -> pd.DataFrame:
        self._calls += 1
        if self._calls <= self._fail_times:
            raise ExtractionError("transient extraction failure")
        return self._frame


@pytest.fixture
def customers_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "customer_id": "CUST1",
                "email": "a@example.com",
                "full_name": "A B",
                "country": "US",
                "signup_date": "2023-01-01",
            },
            {
                "customer_id": "CUST2",
                "email": "b@example.com",
                "full_name": "C D",
                "country": "GB",
                "signup_date": "2023-02-01",
            },
        ]
    )


def _build_service(
    extractor: DataExtractor, run_repo: InMemoryRunRepo | None = None
) -> IngestionService:
    return IngestionService(
        extractor=extractor,
        validation_service=ValidationService(AlwaysValidValidator()),
        customer_repo=InMemoryCustomerRepo(),
        product_repo=InMemoryProductRepo(),
        order_repo=InMemoryOrderRepo(),
        run_repo=run_repo or InMemoryRunRepo(),
        max_retries=3,
        retry_backoff_seconds=0.01,
    )


def test_ingest_customers_happy_path(customers_df: pd.DataFrame) -> None:
    run_repo = InMemoryRunRepo()
    service = _build_service(StaticExtractor({"customers": customers_df}), run_repo)

    run = service.ingest_customers()

    assert run.status == "success"
    assert run.rows_loaded == 2
    assert run.rows_rejected == 0
    assert run_repo.runs[run.run_id].status == "success"


def test_ingest_customers_retries_transient_extraction_errors(customers_df: pd.DataFrame) -> None:
    extractor = FlakyThenOkExtractor(customers_df, fail_times=2)
    service = _build_service(extractor)

    run = service.ingest_customers()

    assert run.status == "success"
    assert extractor._calls == 3


def test_ingest_customers_rejects_invalid_rows() -> None:
    dirty_df = pd.DataFrame(
        [
            {
                "customer_id": "CUST1",
                "email": "not-an-email",
                "full_name": "A B",
                "country": "US",
                "signup_date": "2023-01-01",
            },
            {
                "customer_id": "CUST2",
                "email": "valid@example.com",
                "full_name": "C D",
                "country": "GB",
                "signup_date": "2023-02-01",
            },
        ]
    )
    service = _build_service(StaticExtractor({"customers": dirty_df}))

    run = service.ingest_customers()

    assert run.rows_loaded == 1
    assert run.rows_rejected == 1
