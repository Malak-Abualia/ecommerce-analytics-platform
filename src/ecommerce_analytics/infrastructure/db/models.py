"""SQLAlchemy ORM models -- persistence schema for the `raw` and `ops` schemas.

dbt owns `staging` and `marts`; these ORM models only cover what the Python
application writes directly (raw landing tables + pipeline run metadata).
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ecommerce_analytics.infrastructure.db.base import Base


class CustomerModel(Base):
    __tablename__ = "customers"
    __table_args__ = {"schema": "raw"}

    customer_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    country: Mapped[str] = mapped_column(String(2), nullable=False)
    signup_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    orders: Mapped[list[OrderModel]] = relationship(back_populates="customer")


class ProductModel(Base):
    __tablename__ = "products"
    __table_args__ = {"schema": "raw"}

    product_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    sku: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)


class OrderModel(Base):
    __tablename__ = "orders"
    __table_args__ = {"schema": "raw"}

    order_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    customer_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("raw.customers.customer_id"), nullable=False
    )
    order_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)

    customer: Mapped[CustomerModel] = relationship(back_populates="orders")
    lines: Mapped[list[OrderLineModel]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )


class OrderLineModel(Base):
    __tablename__ = "order_lines"
    __table_args__ = (
        UniqueConstraint("order_id", "product_id", name="uq_order_line_order_product"),
        {"schema": "raw"},
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    order_id: Mapped[str] = mapped_column(String(64), ForeignKey("raw.orders.order_id"))
    product_id: Mapped[str] = mapped_column(String(64), ForeignKey("raw.products.product_id"))
    quantity: Mapped[int] = mapped_column(nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    order: Mapped[OrderModel] = relationship(back_populates="lines")


class PipelineRunModel(Base):
    __tablename__ = "pipeline_runs"
    __table_args__ = {"schema": "ops"}

    run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    source_name: Mapped[str] = mapped_column(String(100), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="running")
    rows_extracted: Mapped[int] = mapped_column(default=0)
    rows_loaded: Mapped[int] = mapped_column(default=0)
    rows_rejected: Mapped[int] = mapped_column(default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
