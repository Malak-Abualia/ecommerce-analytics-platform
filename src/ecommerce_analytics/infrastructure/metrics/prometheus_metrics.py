"""Prometheus metric definitions and a helper to expose them via HTTP.

Metrics are module-level singletons (the Prometheus client convention) so
any part of the codebase can import and increment them without needing a
DI-provided handle. The HTTP exposition server is started once from the
CLI/composition root.
"""

from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram, start_http_server

from ecommerce_analytics.infrastructure.logging.logger import get_logger

logger = get_logger(__name__)

PIPELINE_RUN_DURATION = Histogram(
    "etl_pipeline_run_duration_seconds",
    "Duration of a single dataset ingestion run",
    labelnames=("source",),
)

ROWS_LOADED = Counter(
    "etl_rows_loaded_total",
    "Total rows successfully loaded into the warehouse",
    labelnames=("source",),
)

ROWS_REJECTED = Counter(
    "etl_rows_rejected_total",
    "Total rows rejected during load due to entity validation errors",
    labelnames=("source",),
)

RECORDS_VALIDATED = Counter(
    "etl_records_validated_total",
    "Total records passed through a Great Expectations suite",
    labelnames=("suite",),
)

DATA_QUALITY_FAILURES = Counter(
    "etl_data_quality_failures_total",
    "Number of times a data-quality expectation suite failed",
    labelnames=("suite",),
)

PIPELINE_UP = Gauge(
    "etl_pipeline_up",
    "1 if the last pipeline run for a source succeeded, 0 otherwise",
    labelnames=("source",),
)


def start_metrics_server(port: int, enabled: bool = True) -> None:
    if not enabled:
        logger.info("metrics.disabled")
        return
    start_http_server(port)
    logger.info("metrics.server_started", extra={"port": port})
