"""Application-level ports for pulling raw data and validating it.

Defined in the application layer (rather than domain) because they describe
use-case orchestration contracts, not core business entities. Infrastructure
provides concrete adapters (CSV extractor, Great Expectations validator).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

import pandas as pd


class DataExtractor(ABC):
    """Pulls a named dataset from a source into a pandas DataFrame."""

    @abstractmethod
    def extract(self, source_name: str) -> pd.DataFrame: ...


class DataValidator(ABC):
    """Validates a DataFrame against a named expectation suite."""

    @abstractmethod
    def validate(self, df: pd.DataFrame, suite_name: str) -> ValidationResult: ...


class ValidationResult:
    __slots__ = ("failed_expectations", "statistics", "success", "suite_name")

    def __init__(
        self,
        success: bool,
        suite_name: str,
        failed_expectations: list[str] | None = None,
        statistics: dict[str, Any] | None = None,
    ) -> None:
        self.success = success
        self.suite_name = suite_name
        self.failed_expectations = failed_expectations or []
        self.statistics = statistics or {}
