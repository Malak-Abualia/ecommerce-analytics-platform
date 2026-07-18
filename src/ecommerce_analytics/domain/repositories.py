"""Abstract repository interfaces (ports).

Clean Architecture / Dependency Inversion: the domain and application layers
depend only on these abstractions. Concrete implementations live in
``infrastructure.db.repositories`` and are wired up at the composition root
(``container.py``). This lets tests substitute in-memory fakes without
touching a real database.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable, Sequence

from ecommerce_analytics.domain.entities import Customer, Order, PipelineRun, Product


class CustomerRepository(ABC):
    @abstractmethod
    def add_many(self, customers: Iterable[Customer]) -> int:
        """Upsert customers, returning count written."""

    @abstractmethod
    def get_by_id(self, customer_id: str) -> Customer | None: ...

    @abstractmethod
    def list_all(self) -> Sequence[Customer]: ...


class ProductRepository(ABC):
    @abstractmethod
    def add_many(self, products: Iterable[Product]) -> int: ...

    @abstractmethod
    def get_by_id(self, product_id: str) -> Product | None: ...

    @abstractmethod
    def list_all(self) -> Sequence[Product]: ...


class OrderRepository(ABC):
    @abstractmethod
    def add_many(self, orders: Iterable[Order]) -> int: ...

    @abstractmethod
    def get_by_id(self, order_id: str) -> Order | None: ...

    @abstractmethod
    def list_by_customer(self, customer_id: str) -> Sequence[Order]: ...

    @abstractmethod
    def count(self) -> int: ...


class PipelineRunRepository(ABC):
    """Persists ETL pipeline run history for operational observability."""

    @abstractmethod
    def start_run(self, run: PipelineRun) -> None: ...

    @abstractmethod
    def complete_run(self, run: PipelineRun) -> None: ...

    @abstractmethod
    def get_recent_runs(self, limit: int = 20) -> Sequence[PipelineRun]: ...
