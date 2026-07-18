"""Shared pytest fixtures.

Fixtures here are import-safe for both unit and integration test
sessions. DB-specific fixtures that require a live Postgres live in
``tests/integration/conftest.py`` so unit tests never pay for a DB
connection attempt.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from ecommerce_analytics.domain.entities import Customer, Order, OrderLine, OrderStatus, Product


@pytest.fixture
def sample_customer() -> Customer:
    return Customer(
        customer_id="CUST00001",
        email="jane.doe@example.com",
        full_name="Jane Doe",
        country="US",
        signup_date=datetime(2023, 1, 15, tzinfo=timezone.utc),
    )


@pytest.fixture
def sample_product() -> Product:
    return Product(
        product_id="PROD00001",
        sku="SKU-000001",
        name="Wireless Headphones",
        category="electronics",
        unit_price=Decimal("99.99"),
    )


@pytest.fixture
def sample_order(sample_product: Product) -> Order:
    return Order(
        order_id="ORD000001",
        customer_id="CUST00001",
        order_date=datetime(2024, 3, 1, tzinfo=timezone.utc),
        status=OrderStatus.PAID,
        lines=(
            OrderLine(
                product_id=sample_product.product_id, quantity=2, unit_price=Decimal("99.99")
            ),
        ),
    )
