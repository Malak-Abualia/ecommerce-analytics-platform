#!/usr/bin/env python3
"""One-shot script to create all ORM-managed tables (the `raw` and `ops`
schemas). dbt manages `staging`/`marts` on its own via `dbt run`; this
script only needs to run once per fresh database (also invoked by the
integration test fixtures).
"""
from __future__ import annotations

from ecommerce_analytics.config.settings import get_settings
from ecommerce_analytics.infrastructure.db.base import Base, build_engine
from ecommerce_analytics.infrastructure.db.models import (  # noqa: F401
    CustomerModel,
    OrderLineModel,
    OrderModel,
    PipelineRunModel,
    ProductModel,
)


def main() -> None:
    settings = get_settings()
    engine = build_engine(settings.database.sqlalchemy_url)
    Base.metadata.create_all(engine)
    print("Schema created (raw.*, ops.*).")


if __name__ == "__main__":
    main()
