"""Composition root: wires abstractions to concrete implementations.

This is the *only* place in the codebase that imports both application
interfaces and infrastructure implementations together. Everywhere else
depends on abstractions and receives concrete instances injected from
here -- textbook Dependency Injection without needing a DI framework.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from ecommerce_analytics.application.services.ingestion_service import IngestionService
from ecommerce_analytics.application.services.validation_service import ValidationService
from ecommerce_analytics.config.settings import Settings, get_settings
from ecommerce_analytics.domain.repositories import (
    CustomerRepository,
    OrderRepository,
    PipelineRunRepository,
    ProductRepository,
)
from ecommerce_analytics.infrastructure.db.base import build_engine, build_session_factory
from ecommerce_analytics.infrastructure.db.repositories import (
    SqlAlchemyCustomerRepository,
    SqlAlchemyOrderRepository,
    SqlAlchemyPipelineRunRepository,
    SqlAlchemyProductRepository,
)
from ecommerce_analytics.infrastructure.extract.csv_extractor import CsvDataExtractor
from ecommerce_analytics.infrastructure.logging.logger import configure_logging
from ecommerce_analytics.infrastructure.metrics.prometheus_metrics import start_metrics_server
from ecommerce_analytics.infrastructure.validation.ge_validator import GreatExpectationsValidator


@dataclass
class Container:
    """Lazily-built, cached graph of application dependencies.

    Each property builds its dependency exactly once per container
    instance (``cached_property``), so tests can construct a fresh
    ``Container`` per test case, or override a single property by
    subclassing, without any global mutable state.
    """

    settings: Settings

    @classmethod
    def from_env(cls) -> Container:
        return cls(settings=get_settings())

    def bootstrap_observability(self) -> None:
        configure_logging(
            level=self.settings.observability.log_level,
            fmt=self.settings.observability.log_format,
        )
        start_metrics_server(
            port=self.settings.observability.metrics_port,
            enabled=self.settings.observability.enable_metrics_server,
        )

    @cached_property
    def db_engine(self) -> Engine:
        return build_engine(self.settings.database.sqlalchemy_url)

    @cached_property
    def session_factory(self) -> sessionmaker[Session]:
        return build_session_factory(self.db_engine)

    @cached_property
    def customer_repository(self) -> CustomerRepository:
        return SqlAlchemyCustomerRepository(self.session_factory)

    @cached_property
    def product_repository(self) -> ProductRepository:
        return SqlAlchemyProductRepository(self.session_factory)

    @cached_property
    def order_repository(self) -> OrderRepository:
        return SqlAlchemyOrderRepository(self.session_factory)

    @cached_property
    def pipeline_run_repository(self) -> PipelineRunRepository:
        return SqlAlchemyPipelineRunRepository(self.session_factory)

    @cached_property
    def data_extractor(self) -> CsvDataExtractor:
        return CsvDataExtractor(self.settings.pipeline.raw_data_dir)

    @cached_property
    def data_validator(self) -> GreatExpectationsValidator:
        return GreatExpectationsValidator(
            suites_dir=f"{self.settings.pipeline.ge_data_context_root}/expectations"
        )

    @cached_property
    def validation_service(self) -> ValidationService:
        return ValidationService(self.data_validator)

    @cached_property
    def ingestion_service(self) -> IngestionService:
        return IngestionService(
            extractor=self.data_extractor,
            validation_service=self.validation_service,
            customer_repo=self.customer_repository,
            product_repo=self.product_repository,
            order_repo=self.order_repository,
            run_repo=self.pipeline_run_repository,
            max_retries=self.settings.pipeline.max_retries,
            retry_backoff_seconds=self.settings.pipeline.retry_backoff_seconds,
        )
