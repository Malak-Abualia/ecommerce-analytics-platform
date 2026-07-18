"""Concrete SQLAlchemy implementations of the domain repository interfaces.

Each method opens its own transactional scope via ``session_scope`` so
callers never manage sessions directly (Repository Pattern + Unit-of-Work
lite). Upserts use Postgres' ``ON CONFLICT DO UPDATE`` for idempotent
re-runs, which matters a lot for Airflow tasks that may be retried.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, sessionmaker

from ecommerce_analytics.domain.entities import (
    Customer,
    Order,
    OrderLine,
    OrderStatus,
    PipelineRun,
    Product,
)
from ecommerce_analytics.domain.exceptions import PersistenceError
from ecommerce_analytics.domain.repositories import (
    CustomerRepository,
    OrderRepository,
    PipelineRunRepository,
    ProductRepository,
)
from ecommerce_analytics.infrastructure.db.base import session_scope
from ecommerce_analytics.infrastructure.db.models import (
    CustomerModel,
    OrderLineModel,
    OrderModel,
    PipelineRunModel,
    ProductModel,
)
from ecommerce_analytics.infrastructure.logging.logger import get_logger

logger = get_logger(__name__)


class SqlAlchemyCustomerRepository(CustomerRepository):
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def add_many(self, customers: Iterable[Customer]) -> int:
        rows = [
            {
                "customer_id": c.customer_id,
                "email": c.email,
                "full_name": c.full_name,
                "country": c.country,
                "signup_date": c.signup_date,
            }
            for c in customers
        ]
        if not rows:
            return 0
        try:
            with session_scope(self._session_factory) as session:
                stmt = pg_insert(CustomerModel).values(rows)
                stmt = stmt.on_conflict_do_update(
                    index_elements=[CustomerModel.customer_id],
                    set_={
                        "email": stmt.excluded.email,
                        "full_name": stmt.excluded.full_name,
                        "country": stmt.excluded.country,
                        "signup_date": stmt.excluded.signup_date,
                    },
                )
                session.execute(stmt)
            return len(rows)
        except Exception as exc:
            raise PersistenceError(f"Failed to upsert customers: {exc}") from exc

    def get_by_id(self, customer_id: str) -> Customer | None:
        with session_scope(self._session_factory) as session:
            model = session.get(CustomerModel, customer_id)
            return _to_customer(model) if model else None

    def list_all(self) -> Sequence[Customer]:
        with session_scope(self._session_factory) as session:
            models = session.execute(select(CustomerModel)).scalars().all()
            return [_to_customer(m) for m in models]


class SqlAlchemyProductRepository(ProductRepository):
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def add_many(self, products: Iterable[Product]) -> int:
        rows = [
            {
                "product_id": p.product_id,
                "sku": p.sku,
                "name": p.name,
                "category": p.category,
                "unit_price": p.unit_price,
            }
            for p in products
        ]
        if not rows:
            return 0
        try:
            with session_scope(self._session_factory) as session:
                stmt = pg_insert(ProductModel).values(rows)
                stmt = stmt.on_conflict_do_update(
                    index_elements=[ProductModel.product_id],
                    set_={
                        "sku": stmt.excluded.sku,
                        "name": stmt.excluded.name,
                        "category": stmt.excluded.category,
                        "unit_price": stmt.excluded.unit_price,
                    },
                )
                session.execute(stmt)
            return len(rows)
        except Exception as exc:
            raise PersistenceError(f"Failed to upsert products: {exc}") from exc

    def get_by_id(self, product_id: str) -> Product | None:
        with session_scope(self._session_factory) as session:
            model = session.get(ProductModel, product_id)
            return _to_product(model) if model else None

    def list_all(self) -> Sequence[Product]:
        with session_scope(self._session_factory) as session:
            models = session.execute(select(ProductModel)).scalars().all()
            return [_to_product(m) for m in models]


class SqlAlchemyOrderRepository(OrderRepository):
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def add_many(self, orders: Iterable[Order]) -> int:
        orders = list(orders)
        if not orders:
            return 0
        try:
            with session_scope(self._session_factory) as session:
                order_rows = [
                    {
                        "order_id": o.order_id,
                        "customer_id": o.customer_id,
                        "order_date": o.order_date,
                        "status": o.status.value,
                    }
                    for o in orders
                ]
                order_stmt = pg_insert(OrderModel).values(order_rows)
                order_stmt = order_stmt.on_conflict_do_update(
                    index_elements=[OrderModel.order_id],
                    set_={
                        "customer_id": order_stmt.excluded.customer_id,
                        "order_date": order_stmt.excluded.order_date,
                        "status": order_stmt.excluded.status,
                    },
                )
                session.execute(order_stmt)

                line_rows = [
                    {
                        "order_id": o.order_id,
                        "product_id": line.product_id,
                        "quantity": line.quantity,
                        "unit_price": line.unit_price,
                    }
                    for o in orders
                    for line in o.lines
                ]
                if line_rows:
                    line_stmt = pg_insert(OrderLineModel).values(line_rows)
                    line_stmt = line_stmt.on_conflict_do_update(
                        index_elements=["order_id", "product_id"],
                        set_={
                            "quantity": line_stmt.excluded.quantity,
                            "unit_price": line_stmt.excluded.unit_price,
                        },
                    )
                    session.execute(line_stmt)
            return len(orders)
        except Exception as exc:
            raise PersistenceError(f"Failed to upsert orders: {exc}") from exc

    def get_by_id(self, order_id: str) -> Order | None:
        with session_scope(self._session_factory) as session:
            model = session.get(OrderModel, order_id)
            return _to_order(model) if model else None

    def list_by_customer(self, customer_id: str) -> Sequence[Order]:
        with session_scope(self._session_factory) as session:
            stmt = select(OrderModel).where(OrderModel.customer_id == customer_id)
            models = session.execute(stmt).scalars().all()
            return [_to_order(m) for m in models]

    def count(self) -> int:
        with session_scope(self._session_factory) as session:
            return session.execute(select(func.count()).select_from(OrderModel)).scalar_one()


class SqlAlchemyPipelineRunRepository(PipelineRunRepository):
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def start_run(self, run: PipelineRun) -> None:
        with session_scope(self._session_factory) as session:
            session.add(
                PipelineRunModel(
                    run_id=run.run_id,
                    source_name=run.source_name,
                    started_at=run.started_at,
                    status="running",
                )
            )

    def complete_run(self, run: PipelineRun) -> None:
        with session_scope(self._session_factory) as session:
            model = session.get(PipelineRunModel, run.run_id)
            if model is None:
                logger.warning("pipeline_run.not_found_on_complete", extra={"run_id": run.run_id})
                return
            model.finished_at = run.finished_at
            model.status = run.status
            model.rows_extracted = run.rows_extracted
            model.rows_loaded = run.rows_loaded
            model.rows_rejected = run.rows_rejected
            model.error_message = run.error_message

    def get_recent_runs(self, limit: int = 20) -> Sequence[PipelineRun]:
        with session_scope(self._session_factory) as session:
            stmt = (
                select(PipelineRunModel).order_by(PipelineRunModel.started_at.desc()).limit(limit)
            )
            models = session.execute(stmt).scalars().all()
            return [
                PipelineRun(
                    run_id=m.run_id,
                    started_at=m.started_at,
                    source_name=m.source_name,
                    rows_extracted=m.rows_extracted,
                    rows_loaded=m.rows_loaded,
                    rows_rejected=m.rows_rejected,
                    finished_at=m.finished_at,
                    status=m.status,
                    error_message=m.error_message,
                )
                for m in models
            ]


def _to_customer(m: CustomerModel) -> Customer:
    return Customer(
        customer_id=m.customer_id,
        email=m.email,
        full_name=m.full_name,
        country=m.country,
        signup_date=m.signup_date,
    )


def _to_product(m: ProductModel) -> Product:
    return Product(
        product_id=m.product_id,
        sku=m.sku,
        name=m.name,
        category=m.category,
        unit_price=m.unit_price,
    )


def _to_order(m: OrderModel) -> Order:
    return Order(
        order_id=m.order_id,
        customer_id=m.customer_id,
        order_date=m.order_date,
        status=OrderStatus(m.status),
        lines=tuple(
            OrderLine(
                product_id=line.product_id, quantity=line.quantity, unit_price=line.unit_price
            )
            for line in m.lines
        ),
    )
