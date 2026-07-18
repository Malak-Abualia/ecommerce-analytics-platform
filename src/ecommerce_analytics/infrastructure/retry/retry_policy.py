"""Retry policy for transient infrastructure failures.

Thin wrapper around ``tenacity`` that gives us one consistent retry
strategy (exponential backoff + jitter, capped attempts, structured
logging on each retry) used across extraction, DB writes, and any other
IO-bound operation prone to transient failure.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import ParamSpec, TypeVar

from tenacity import (
    RetryCallState,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from ecommerce_analytics.infrastructure.logging.logger import get_logger

logger = get_logger(__name__)

P = ParamSpec("P")
T = TypeVar("T")


def _log_retry(retry_state: RetryCallState) -> None:
    exc = retry_state.outcome.exception() if retry_state.outcome else None
    logger.warning(
        "retry.attempt",
        extra={
            "attempt_number": retry_state.attempt_number,
            "exception": repr(exc) if exc else None,
        },
    )


def with_retry(
    *,
    max_attempts: int = 3,
    backoff_seconds: float = 2.0,
    exceptions: tuple[type[Exception], ...] = (Exception,),
) -> Callable[[Callable[P, T]], Callable[P, T]]:
    """Return a decorator applying exponential-backoff retry to a function.

    Parameterized (rather than a bare ``@retry``) so call sites can tune
    behavior per operation, e.g. more attempts for flaky network extraction,
    fewer for idempotency-sensitive DB writes.
    """
    return retry(
        reraise=True,
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential_jitter(initial=backoff_seconds, max=backoff_seconds * 10),
        retry=retry_if_exception_type(exceptions),
        before_sleep=_log_retry,
    )
