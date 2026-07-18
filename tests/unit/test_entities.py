"""Unit tests for domain entities -- pure business-rule validation, no IO."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest

from ecommerce_analytics.domain.entities import (
    Customer,
    Order,
    OrderLine,
    OrderStatus,
    Product,
)
from ecommerce_analytics.domain.exceptions import EntityValidationError

pytestmark = pytest.mark.unit


class TestCustomer:
    def test_valid_customer_constructs(self, sample_customer: Customer) -> None:
        assert sample_customer.customer_id == "CUST00001"

    def test_invalid_email_raises(self) -> None:
        with pytest.raises(EntityValidationError):
            Customer(
                customer_id="CUST1",
                email="not-an-email",
                full_name="Jane Doe",
                country="US",
                signup_date=datetime(2023, 1, 1, tzinfo=timezone.utc),
            )

    def test_empty_customer_id_raises(self) -> None:
        with pytest.raises(EntityValidationError):
            Customer(
                customer_id="",
                email="a@b.com",
                full_name="Jane Doe",
                country="US",
                signup_date=datetime(2023, 1, 1, tzinfo=timezone.utc),
            )


class TestProduct:
    def test_negative_price_raises(self) -> None:
        with pytest.raises(EntityValidationError):
            Product(
                product_id="P1", sku="S1", name="Thing", category="misc", unit_price=Decimal("-1")
            )

    def test_zero_price_is_allowed(self) -> None:
        product = Product(
            product_id="P1", sku="S1", name="Free Thing", category="misc", unit_price=Decimal("0")
        )
        assert product.unit_price == Decimal("0")


class TestOrderLine:
    @pytest.mark.parametrize("quantity", [0, -1, -100])
    def test_non_positive_quantity_raises(self, quantity: int) -> None:
        with pytest.raises(EntityValidationError):
            OrderLine(product_id="P1", quantity=quantity, unit_price=Decimal("10"))

    def test_line_total_computed_correctly(self) -> None:
        line = OrderLine(product_id="P1", quantity=3, unit_price=Decimal("10.50"))
        assert line.line_total == Decimal("31.50")


class TestOrder:
    def test_order_without_lines_raises(self) -> None:
        with pytest.raises(EntityValidationError):
            Order(
                order_id="O1",
                customer_id="C1",
                order_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
                status=OrderStatus.PENDING,
                lines=(),
            )

    def test_total_amount_sums_all_lines(self, sample_order: Order) -> None:
        assert sample_order.total_amount == Decimal("199.98")

    def test_item_count_sums_quantities(self, sample_order: Order) -> None:
        assert sample_order.item_count == 2

    @pytest.mark.parametrize(
        "status,expected",
        [
            (OrderStatus.PENDING, False),
            (OrderStatus.PAID, False),
            (OrderStatus.SHIPPED, False),
            (OrderStatus.DELIVERED, True),
            (OrderStatus.CANCELLED, True),
            (OrderStatus.REFUNDED, True),
        ],
    )
    def test_is_terminal(self, sample_order: Order, status: OrderStatus, expected: bool) -> None:
        terminal_order = Order(
            order_id=sample_order.order_id,
            customer_id=sample_order.customer_id,
            order_date=sample_order.order_date,
            status=status,
            lines=sample_order.lines,
        )
        assert terminal_order.is_terminal() is expected
