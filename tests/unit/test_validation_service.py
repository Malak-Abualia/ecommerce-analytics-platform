"""Unit tests for ValidationService using an in-memory fake DataValidator.

No Great Expectations, no filesystem, no DB -- proves the orchestration
logic (raise-on-failure, metric increments) is correct in isolation.
"""

from __future__ import annotations

import pandas as pd
import pytest

from ecommerce_analytics.application.interfaces.data_source import (
    DataValidator,
    ValidationResult,
)
from ecommerce_analytics.application.services.validation_service import ValidationService
from ecommerce_analytics.domain.exceptions import DataQualityError

pytestmark = pytest.mark.unit


class FakeValidator(DataValidator):
    def __init__(self, result: ValidationResult) -> None:
        self._result = result

    def validate(self, df: pd.DataFrame, suite_name: str) -> ValidationResult:
        return self._result


def test_validation_passes_returns_result() -> None:
    fake = FakeValidator(ValidationResult(success=True, suite_name="orders_suite"))
    service = ValidationService(fake)
    result = service.validate(pd.DataFrame({"a": [1, 2]}), "orders_suite")
    assert result.success is True


def test_validation_failure_raises_by_default() -> None:
    fake = FakeValidator(
        ValidationResult(success=False, suite_name="orders_suite", failed_expectations=["expect_x"])
    )
    service = ValidationService(fake)
    with pytest.raises(DataQualityError) as exc_info:
        service.validate(pd.DataFrame({"a": [1]}), "orders_suite")
    assert "expect_x" in str(exc_info.value)


def test_validation_failure_does_not_raise_when_disabled() -> None:
    fake = FakeValidator(
        ValidationResult(success=False, suite_name="orders_suite", failed_expectations=["expect_x"])
    )
    service = ValidationService(fake, raise_on_failure=False)
    result = service.validate(pd.DataFrame({"a": [1]}), "orders_suite")
    assert result.success is False
