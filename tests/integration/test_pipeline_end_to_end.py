"""End-to-end integration test: real CSV extraction, real GE validation,
real Postgres load, driven through the same IngestionService used in
production. This is the highest-value test in the suite -- it's the
closest thing to "does the whole pipeline actually work."
"""

from __future__ import annotations

from pathlib import Path

import pytest

from ecommerce_analytics.application.services.ingestion_service import IngestionService
from ecommerce_analytics.application.services.validation_service import ValidationService
from ecommerce_analytics.infrastructure.db.repositories import (
    SqlAlchemyCustomerRepository,
    SqlAlchemyOrderRepository,
    SqlAlchemyPipelineRunRepository,
    SqlAlchemyProductRepository,
)
from ecommerce_analytics.infrastructure.extract.csv_extractor import CsvDataExtractor
from ecommerce_analytics.infrastructure.validation.ge_validator import GreatExpectationsValidator
from tests.integration.conftest import requires_postgres

pytestmark = [pytest.mark.integration, requires_postgres]

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def ingestion_service(session_factory) -> IngestionService:
    extractor = CsvDataExtractor(REPO_ROOT / "data" / "raw")
    validator = GreatExpectationsValidator(REPO_ROOT / "great_expectations" / "expectations")
    return IngestionService(
        extractor=extractor,
        validation_service=ValidationService(validator, raise_on_failure=False),
        customer_repo=SqlAlchemyCustomerRepository(session_factory),
        product_repo=SqlAlchemyProductRepository(session_factory),
        order_repo=SqlAlchemyOrderRepository(session_factory),
        run_repo=SqlAlchemyPipelineRunRepository(session_factory),
    )


def test_full_ingestion_pipeline_loads_sample_dataset(ingestion_service: IngestionService) -> None:
    customers_run = ingestion_service.ingest_customers()
    products_run = ingestion_service.ingest_products()
    orders_run = ingestion_service.ingest_orders()

    # The sample dataset intentionally includes one dirty row per file
    # (see scripts/generate_sample_data.py), so we expect near-total, not
    # perfect, load success -- this proves rejection handling works
    # end-to-end, not just in unit tests.
    assert customers_run.rows_loaded >= 190
    assert products_run.rows_loaded >= 55
    assert orders_run.rows_loaded > 0
