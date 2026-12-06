
import pytest

from unittest.mock import patch

from skilltest.adapters.retry import retry_api_call


def test_returns_success_without_retry():
    result = retry_api_call(
        lambda: "success",
        should_retry=lambda error: True,
    )

    assert result == "success"


def test_retries_then_succeeds():
    attempts = 0

    def flaky_call():
        nonlocal attempts
        attempts += 1

        if attempts < 3:
            raise RuntimeError("temporary failure")

        return "success"

    with patch("skilltest.adapters.retry.time.sleep"):
        result = retry_api_call(
            flaky_call,
            should_retry=lambda error: True,
            max_retries=3,
        )

    assert result == "success"
    assert attempts == 3


def test_stops_after_max_retries():
    attempts = 0

    def failing_call():
        nonlocal attempts
        attempts += 1
        raise RuntimeError("temporary failure")

    with patch("skilltest.adapters.retry.time.sleep"):
        with pytest.raises(RuntimeError, match="temporary failure"):
            retry_api_call(
                failing_call,
                should_retry=lambda error: True,
                max_retries=2,
            )

    assert attempts == 3


def test_does_not_retry_non_retryable_error():
    attempts = 0

    def failing_call():
        nonlocal attempts
        attempts += 1
        raise ValueError("invalid request")

    with pytest.raises(ValueError, match="invalid request"):
        retry_api_call(
            failing_call,
            should_retry=lambda error: False,
            max_retries=3,
        )

    assert attempts == 1


def test_rejects_negative_retries():
    with pytest.raises(ValueError, match="max_retries"):
        retry_api_call(
            lambda: "success",
            should_retry=lambda error: True,
            max_retries=-1,
        )
