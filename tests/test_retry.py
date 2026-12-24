
import pytest

from unittest.mock import patch
from types import SimpleNamespace
from skilltest.adapters.retry import (
    get_retry_after,
    retry_api_call,
)
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime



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


def test_respects_retry_after_header():
    attempts = 0
    error = RuntimeError("rate limited")
    error.response = SimpleNamespace(
        headers={"retry-after": "4"}
    )

    def failing_once():
        nonlocal attempts
        attempts += 1

        if attempts == 1:
            raise error

        return "success"

    with patch("skilltest.adapters.retry.time.sleep") as mock_sleep:
        result = retry_api_call(
            failing_once,
            should_retry=lambda error: True,
        )

    assert result == "success"
    mock_sleep.assert_called_once_with(4.0)


def test_prefers_retry_after_ms_header():
    attempts = 0
    error = RuntimeError("rate limited")
    error.response = SimpleNamespace(
        headers={
            "retry-after-ms": "2500",
            "retry-after": "9",
        }
    )

    def failing_once():
        nonlocal attempts
        attempts += 1

        if attempts == 1:
            raise error

        return "success"

    with patch("skilltest.adapters.retry.time.sleep") as mock_sleep:
        result = retry_api_call(
            failing_once,
            should_retry=lambda error: True,
        )

    assert result == "success"
    mock_sleep.assert_called_once_with(2.5)


def test_uses_exponential_backoff_with_max_delay():
    attempts = 0

    def failing_call():
        nonlocal attempts
        attempts += 1

        if attempts < 4:
            raise RuntimeError("temporary failure")

        return "success"

    with (
        patch(
            "skilltest.adapters.retry.random.uniform",
            side_effect=lambda low, high: high,
        ),
        patch("skilltest.adapters.retry.time.sleep") as mock_sleep,
    ):
        result = retry_api_call(
            failing_call,
            should_retry=lambda error: True,
            max_retries=3,
            base_delay=1,
            max_delay=3,
        )

    assert result == "success"
    assert [item.args[0] for item in mock_sleep.call_args_list] == [
        1,
        2,
        3,
    ]


@pytest.mark.parametrize(
    ("base_delay", "max_delay"),
    [
        (-1, 30),
        (1, -1),
    ],
)
def test_rejects_negative_delays(base_delay, max_delay):
    with pytest.raises(ValueError, match="Retry delays"):
        retry_api_call(
            lambda: "success",
            should_retry=lambda error: True,
            base_delay=base_delay,
            max_delay=max_delay,
        )


def test_parses_http_date_retry_after():
    retry_at = datetime.now(timezone.utc) + timedelta(seconds=30)

    error = RuntimeError("rate limited")
    error.response = SimpleNamespace(
        headers={
            "retry-after": format_datetime(retry_at),
        }
    )

    delay = get_retry_after(error)

    assert delay is not None
    assert 28 <= delay <= 30


def test_expired_http_date_returns_zero():
    retry_at = datetime.now(timezone.utc) - timedelta(seconds=10)

    error = RuntimeError("rate limited")
    error.response = SimpleNamespace(
        headers={
            "retry-after": format_datetime(retry_at),
        }
    )

    assert get_retry_after(error) == 0.0


def test_invalid_retry_after_date_returns_none():
    error = RuntimeError("rate limited")
    error.response = SimpleNamespace(
        headers={
            "retry-after": "not-a-valid-date",
        }
    )

    assert get_retry_after(error) is None


@pytest.mark.parametrize("max_retries", [True, False, 1.5, "3", -1])
def test_rejects_invalid_max_retries(max_retries):
    with pytest.raises(ValueError, match="max_retries"):
        retry_api_call(
            lambda: "success",
            should_retry=lambda error: True,
            max_retries=max_retries,
        )


@pytest.mark.parametrize(
    ("base_delay", "max_delay"),
    [
        (True, 30),
        (1, False),
        ("1", 30),
        (1, "30"),
        (float("inf"), 30),
        (1, float("inf")),
        (float("nan"), 30),
        (1, float("nan")),
    ],
)
def test_rejects_invalid_delay_values(base_delay, max_delay):
    with pytest.raises(ValueError, match="Retry delays"):
        retry_api_call(
            lambda: "success",
            should_retry=lambda error: True,
            base_delay=base_delay,
            max_delay=max_delay,
        )


def test_zero_retries_makes_only_one_attempt():
    attempts = 0

    def failing_call():
        nonlocal attempts
        attempts += 1
        raise RuntimeError("temporary failure")

    with pytest.raises(RuntimeError, match="temporary failure"):
        retry_api_call(
            failing_call,
            should_retry=lambda error: True,
            max_retries=0,
        )

    assert attempts == 1


def test_zero_delays_are_valid():
    attempts = 0

    def failing_once():
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError("temporary failure")
        return "success"

    with patch("skilltest.adapters.retry.time.sleep") as mock_sleep:
        result = retry_api_call(
            failing_once,
            should_retry=lambda error: True,
            base_delay=0,
            max_delay=0,
        )

    assert result == "success"
    mock_sleep.assert_called_once_with(0)


def test_retry_after_is_capped_by_max_delay():
    attempts = 0
    error = RuntimeError("rate limited")
    error.response = SimpleNamespace(
        headers={"retry-after": "60"}
    )

    def failing_once():
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise error
        return "success"

    with patch("skilltest.adapters.retry.time.sleep") as mock_sleep:
        result = retry_api_call(
            failing_once,
            should_retry=lambda error: True,
            max_delay=5,
        )

    assert result == "success"
    mock_sleep.assert_called_once_with(5)


@pytest.mark.parametrize(
    "header_value",
    [None, "", "invalid", "NaN", "inf", object()],
)
def test_malformed_retry_after_header_returns_none(header_value):
    error = RuntimeError("rate limited")
    error.response = SimpleNamespace(
        headers={"retry-after": header_value}
    )

    assert get_retry_after(error) is None


def test_malformed_retry_after_ms_falls_back_to_retry_after():
    error = RuntimeError("rate limited")
    error.response = SimpleNamespace(
        headers={
            "retry-after-ms": "invalid",
            "retry-after": "4",
        }
    )

    assert get_retry_after(error) == 4.0

def test_before_attempt_runs_before_api_call():
    events = []

    result = retry_api_call(
        lambda: events.append("call") or "success",
        should_retry=lambda error: False,
        before_attempt=lambda: events.append("before"),
    )

    assert result == "success"
    assert events == ["before", "call"]


def test_before_attempt_runs_for_every_retry():
    attempts = 0
    pacing_calls = []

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
            before_attempt=lambda: pacing_calls.append("paced"),
            max_retries=3,
        )

    assert result == "success"
    assert attempts == 3
    assert len(pacing_calls) == 3


def test_before_attempt_error_is_not_retried():
    attempts = 0

    def failing_callback():
        raise RuntimeError("pacing failure")

    def api_call():
        nonlocal attempts
        attempts += 1
        return "success"

    with pytest.raises(RuntimeError, match="pacing failure"):
        retry_api_call(
            api_call,
            should_retry=lambda error: True,
            before_attempt=failing_callback,
        )

    assert attempts == 0