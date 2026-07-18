"""Domain-level exceptions.

These are framework-agnostic and represent business rule violations or
domain invariants being broken. Infrastructure code translates low-level
errors (DB errors, HTTP errors, etc.) into these before they cross the
application boundary.
"""

from __future__ import annotations


class DomainError(Exception):
    """Base class for all domain errors."""


class EntityValidationError(DomainError):
    """Raised when an entity fails its own invariants."""


class RecordNotFoundError(DomainError):
    """Raised when a repository lookup finds no matching record."""

    def __init__(self, entity_name: str, identifier: object) -> None:
        self.entity_name = entity_name
        self.identifier = identifier
        super().__init__(f"{entity_name} not found for identifier={identifier!r}")


class DuplicateRecordError(DomainError):
    """Raised when attempting to insert a record that violates uniqueness."""


class DataQualityError(DomainError):
    """Raised when a dataset fails validation rules before being persisted."""

    def __init__(self, suite_name: str, failed_expectations: list[str]) -> None:
        self.suite_name = suite_name
        self.failed_expectations = failed_expectations
        super().__init__(
            f"Data quality suite '{suite_name}' failed: {len(failed_expectations)} "
            f"expectation(s) not met: {failed_expectations}"
        )


class ExtractionError(DomainError):
    """Raised when a data source cannot be read/extracted."""


class PersistenceError(DomainError):
    """Raised when the persistence layer cannot complete an operation."""
