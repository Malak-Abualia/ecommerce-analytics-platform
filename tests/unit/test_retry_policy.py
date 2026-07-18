"""Unit tests for the retry decorator -- verifies backoff/give-up behavior
without any real sleeping (patches tenacity's wait to be instantaneous)."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from ecommerce_analytics.infrastructure.retry.retry_policy import with_retry

pytestmark = pytest.mark.unit


class FlakyError(Exception):
    pass


@patch("time.sleep", return_value=None)
def test_succeeds_after_transient_failures(_mock_sleep) -> None:
    calls = {"count": 0}

    @with_retry(max_attempts=3, backoff_seconds=0.01, exceptions=(FlakyError,))
    def flaky() -> str:
        calls["count"] += 1
        if calls["count"] < 3:
            raise FlakyError("transient")
        return "ok"

    assert flaky() == "ok"
    assert calls["count"] == 3


@patch("time.sleep", return_value=None)
def test_gives_up_after_max_attempts(_mock_sleep) -> None:
    calls = {"count": 0}

    @with_retry(max_attempts=2, backoff_seconds=0.01, exceptions=(FlakyError,))
    def always_fails() -> None:
        calls["count"] += 1
        raise FlakyError("permanent")

    with pytest.raises(FlakyError):
        always_fails()
    assert calls["count"] == 2


@patch("time.sleep", return_value=None)
def test_does_not_retry_unlisted_exceptions(_mock_sleep) -> None:
    calls = {"count": 0}

    @with_retry(max_attempts=5, backoff_seconds=0.01, exceptions=(FlakyError,))
    def wrong_error() -> None:
        calls["count"] += 1
        raise ValueError("not retryable")

    with pytest.raises(ValueError):
        wrong_error()
    assert calls["count"] == 1
