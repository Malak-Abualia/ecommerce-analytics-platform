"""Core domain entities.

Plain, framework-free dataclasses that encode the business rules of the
e-commerce domain. They must never import SQLAlchemy, pandas, or any
infrastructure concern -- that's what keeps the domain layer testable in
isolation and reusable regardless of storage/framework choices.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import Enum

from ecommerce_analytics.domain.exceptions import EntityValidationError


class OrderStatus(str, Enum):
    PENDING = "pending"
    PAID = "paid"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


@dataclass(frozen=True, slots=True)
class Customer:
    customer_id: str
    email: str
    full_name: str
    country: str
    signup_date: datetime

    def __post_init__(self) -> None:
        if "@" not in self.email:
            raise EntityValidationError(
                f"Invalid email for customer {self.customer_id}: {self.email}"
            )
        if not self.customer_id:
            raise EntityValidationError("customer_id must not be empty")


@dataclass(frozen=True, slots=True)
class Product:
    product_id: str
    sku: str
    name: str
    category: str
    unit_price: Decimal

    def __post_init__(self) -> None:
        if self.unit_price < 0:
            raise EntityValidationError(
                f"Product {self.product_id} has negative unit_price={self.unit_price}"
            )


@dataclass(frozen=True, slots=True)
class OrderLine:
    product_id: str
    quantity: int
    unit_price: Decimal

    def __post_init__(self) -> None:
        if self.quantity <= 0:
            raise EntityValidationError(f"OrderLine quantity must be positive, got {self.quantity}")
        if self.unit_price < 0:
            raise EntityValidationError("OrderLine unit_price must be non-negative")

    @property
    def line_total(self) -> Decimal:
        return self.unit_price * self.quantity


@dataclass(frozen=True, slots=True)
class Order:
    order_id: str
    customer_id: str
    order_date: datetime
    status: OrderStatus
    lines: tuple[OrderLine, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if not self.lines:
            raise EntityValidationError(f"Order {self.order_id} must contain at least one line")

    @property
    def total_amount(self) -> Decimal:
        return sum((line.line_total for line in self.lines), Decimal("0"))

    @property
    def item_count(self) -> int:
        return sum(line.quantity for line in self.lines)

    def is_terminal(self) -> bool:
        return self.status in {OrderStatus.DELIVERED, OrderStatus.CANCELLED, OrderStatus.REFUNDED}


@dataclass(frozen=True, slots=True)
class PipelineRun:
    """Represents a single execution of the ETL pipeline, used for observability."""

    run_id: str
    started_at: datetime
    source_name: str
    rows_extracted: int = 0
    rows_loaded: int = 0
    rows_rejected: int = 0
    finished_at: datetime | None = None
    status: str = "running"
    error_message: str | None = None

    def duration_seconds(self) -> float | None:
        if self.finished_at is None:
            return None
        return (self.finished_at - self.started_at).total_seconds()
