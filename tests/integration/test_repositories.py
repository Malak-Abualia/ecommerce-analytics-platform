"""Integration tests for SQLAlchemy repository implementations.

Exercises real upsert/idempotency behavior against Postgres -- something
that cannot be verified with in-memory fakes (SQLite doesn't support
``ON CONFLICT ... DO UPDATE`` the same way, and behavior around FKs/schemas
only fully manifests against the real engine).
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from ecommerce_analytics.domain.entities import Customer, Order, OrderLine, OrderStatus, Product
from ecommerce_analytics.infrastructure.db.repositories import (
    SqlAlchemyCustomerRepository,
    SqlAlchemyOrderRepository,
    SqlAlchemyProductRepository,
)
from tests.integration.conftest import requires_postgres

pytestmark = [pytest.mark.integration, requires_postgres]


def test_customer_upsert_is_idempotent(session_factory) -> None:
    repo = SqlAlchemyCustomerRepository(session_factory)
    customer = Customer(
        customer_id="CUST1",
        email="a@example.com",
        full_name="A B",
        country="US",
        signup_date=datetime(2023, 1, 1, tzinfo=timezone.utc),
    )

    assert repo.add_many([customer]) == 1
    assert repo.add_many([customer]) == 1  # re-run should not fail or duplicate

    fetched = repo.get_by_id("CUST1")
    assert fetched is not None
    assert fetched.email == "a@example.com"


def test_customer_upsert_updates_changed_fields(session_factory) -> None:
    repo = SqlAlchemyCustomerRepository(session_factory)
    base = Customer(
        customer_id="CUST1",
        email="old@example.com",
        full_name="A B",
        country="US",
        signup_date=datetime(2023, 1, 1, tzinfo=timezone.utc),
    )
    repo.add_many([base])

    updated = Customer(
        customer_id="CUST1",
        email="new@example.com",
        full_name="A B",
        country="US",
        signup_date=datetime(2023, 1, 1, tzinfo=timezone.utc),
    )
    repo.add_many([updated])

    fetched = repo.get_by_id("CUST1")
    assert fetched.email == "new@example.com"


def test_product_repository_list_all(session_factory) -> None:
    repo = SqlAlchemyProductRepository(session_factory)
    products = [
        Product(
            product_id=f"P{i}",
            sku=f"SKU{i}",
            name=f"Item {i}",
            category="misc",
            unit_price=Decimal("9.99"),
        )
        for i in range(3)
    ]
    repo.add_many(products)
    assert len(repo.list_all()) == 3


def test_order_repository_persists_lines(session_factory) -> None:
    customer_repo = SqlAlchemyCustomerRepository(session_factory)
    product_repo = SqlAlchemyProductRepository(session_factory)
    order_repo = SqlAlchemyOrderRepository(session_factory)

    customer_repo.add_many(
        [
            Customer(
                customer_id="CUST1",
                email="a@example.com",
                full_name="A",
                country="US",
                signup_date=datetime(2023, 1, 1, tzinfo=timezone.utc),
            )
        ]
    )
    product_repo.add_many(
        [
            Product(
                product_id="P1",
                sku="SKU1",
                name="Item",
                category="misc",
                unit_price=Decimal("10.00"),
            )
        ]
    )

    order = Order(
        order_id="O1",
        customer_id="CUST1",
        order_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        status=OrderStatus.PAID,
        lines=(OrderLine(product_id="P1", quantity=2, unit_price=Decimal("10.00")),),
    )
    assert order_repo.add_many([order]) == 1

    fetched = order_repo.get_by_id("O1")
    assert fetched is not None
    assert fetched.total_amount == Decimal("20.00")
    assert order_repo.count() == 1
