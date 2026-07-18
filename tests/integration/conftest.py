"""Fixtures for integration tests requiring a live PostgreSQL instance.

Tests here are marked ``@pytest.mark.integration`` and are skipped
automatically if no reachable Postgres is configured (so `make test-unit`
never needs Docker, while `make test-integration` / CI's integration job
spins up the real thing via docker-compose or a GitHub Actions services
container).
"""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from ecommerce_analytics.infrastructure.db.base import Base, build_engine, build_session_factory

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg2://ecommerce_app:change_me_in_prod@localhost:5432/ecommerce_test",
)


def _postgres_available() -> bool:
    try:
        engine = build_engine(TEST_DATABASE_URL)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


requires_postgres = pytest.mark.skipif(
    not _postgres_available(), reason="No reachable test PostgreSQL instance"
)


@pytest.fixture(scope="session")
def engine():
    eng = build_engine(TEST_DATABASE_URL)
    with eng.connect() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS raw"))
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS ops"))
        conn.commit()
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture
def session_factory(engine) -> sessionmaker[Session]:
    return build_session_factory(engine)


@pytest.fixture(autouse=True)
def _clean_tables(engine) -> Iterator[None]:
    yield
    with engine.connect() as conn:
        for table in (
            "raw.order_lines",
            "raw.orders",
            "raw.products",
            "raw.customers",
            "ops.pipeline_runs",
        ):
            conn.execute(text(f"TRUNCATE TABLE {table} CASCADE"))
        conn.commit()
