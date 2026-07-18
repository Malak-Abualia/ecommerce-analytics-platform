"""Great Expectations adapter implementing the ``DataValidator`` port.

Uses the modern (fluent) ``PandasDataset``-free API by validating an
in-memory DataFrame against a suite loaded from the checked-in
``great_expectations/expectations/*.json`` files. Kept deliberately thin --
all the actual rules live declaratively in the JSON suites, not in code,
so data analysts can extend them without touching Python.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import great_expectations as gx
import pandas as pd

from ecommerce_analytics.application.interfaces.data_source import (
    DataValidator,
    ValidationResult,
)
from ecommerce_analytics.infrastructure.logging.logger import get_logger

logger = get_logger(__name__)


class GreatExpectationsValidator(DataValidator):
    """Loads a JSON expectation suite and validates a DataFrame against it.

    This does not require a full GE DataContext / checkpoint setup at
    runtime (that's exercised separately via ``great_expectations checkpoint
    run`` in CI/Airflow) -- it gives the application layer a fast, direct
    way to validate a DataFrame in-process using the same suite definitions.
    """

    def __init__(self, suites_dir: str | Path) -> None:
        self._suites_dir = Path(suites_dir)

    def _load_suite(self, suite_name: str) -> dict[str, Any]:
        path = self._suites_dir / f"{suite_name.replace('_suite', '')}_suite.json"
        if not path.exists():
            raise FileNotFoundError(f"Expectation suite not found: {path}")
        loaded: dict[str, Any] = json.loads(path.read_text())
        return loaded

    def validate(self, df: pd.DataFrame, suite_name: str) -> ValidationResult:
        suite = self._load_suite(suite_name)
        context = gx.get_context(mode="ephemeral")
        data_source = context.data_sources.add_pandas(f"{suite_name}_datasource")
        data_asset = data_source.add_dataframe_asset(name=f"{suite_name}_asset")
        batch_definition = data_asset.add_batch_definition_whole_dataframe(f"{suite_name}_batch")
        batch = batch_definition.get_batch(batch_parameters={"dataframe": df})

        failed: list[str] = []
        stats: dict[str, Any] = {"evaluated": 0, "successful": 0}

        for expectation_cfg in suite.get("expectations", []):
            exp_type = expectation_cfg["expectation_type"]
            kwargs = expectation_cfg.get("kwargs", {})
            try:
                expectation_cls = getattr(gx.expectations, _to_class_name(exp_type))
                expectation = expectation_cls(**kwargs)
                result = batch.validate(expectation)
                stats["evaluated"] += 1
                if result.success:
                    stats["successful"] += 1
                else:
                    failed.append(exp_type)
            except Exception:
                logger.exception("validation.expectation_error", extra={"expectation": exp_type})
                failed.append(exp_type)

        success = len(failed) == 0
        logger.info(
            "validation.suite_complete",
            extra={"suite": suite_name, "success": success, "failed_count": len(failed)},
        )
        return ValidationResult(
            success=success, suite_name=suite_name, failed_expectations=failed, statistics=stats
        )


def _to_class_name(expectation_type: str) -> str:
    """Convert e.g. 'expect_column_values_to_not_be_null' to 'ExpectColumnValuesToNotBeNull'."""
    return "".join(part.capitalize() for part in expectation_type.split("_"))
