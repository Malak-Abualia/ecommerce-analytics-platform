"""SQLAlchemy engine/session plumbing.

Isolated in its own module so exactly one place constructs the ``Engine``
and ``sessionmaker``. Everything else receives a ``Session`` via
dependency injection (see ``container.py``), never by importing a global
session directly -- this keeps repositories unit-testable against SQLite
or a fully mocked session.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    """Shared declarative base for all ORM models."""


def build_engine(database_url: str, *, echo: bool = False, pool_pre_ping: bool = True) -> Engine:
    return create_engine(database_url, echo=echo, pool_pre_ping=pool_pre_ping)


def build_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


@contextmanager
def session_scope(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    """Provide a transactional scope: commits on success, rolls back on error."""
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
