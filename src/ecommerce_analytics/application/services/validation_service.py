"""Use case: validate extracted data before it is loaded into the warehouse."""

from __future__ import annotations

import pandas as pd

from ecommerce_analytics.application.interfaces.data_source import (
    DataValidator,
    ValidationResult,
)
from ecommerce_analytics.domain.exceptions import DataQualityError
from ecommerce_analytics.infrastructure.logging.logger import get_logger
from ecommerce_analytics.infrastructure.metrics.prometheus_metrics import (
    DATA_QUALITY_FAILURES,
    RECORDS_VALIDATED,
)

logger = get_logger(__name__)


class ValidationService:
    """Orchestrates data-quality validation using an injected ``DataValidator``.

    Fails loud by default: a suite failure raises ``DataQualityError`` so
    the caller (pipeline/DAG) can decide whether to halt, quarantine, or
    alert. This mirrors how quality gates work in production ELT systems --
    bad data should never silently reach the marts layer.
    """

    def __init__(self, validator: DataValidator, *, raise_on_failure: bool = True) -> None:
        self._validator = validator
        self._raise_on_failure = raise_on_failure

    def validate(self, df: pd.DataFrame, suite_name: str) -> ValidationResult:
        logger.info("validation.start", extra={"suite": suite_name, "rows": len(df)})
        result = self._validator.validate(df, suite_name)
        RECORDS_VALIDATED.labels(suite=suite_name).inc(len(df))

        if not result.success:
            DATA_QUALITY_FAILURES.labels(suite=suite_name).inc()
            logger.error(
                "validation.failed",
                extra={"suite": suite_name, "failed": result.failed_expectations},
            )
            if self._raise_on_failure:
                raise DataQualityError(suite_name, result.failed_expectations)
        else:
            logger.info("validation.passed", extra={"suite": suite_name})

        return result
