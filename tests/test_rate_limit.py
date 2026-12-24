import pytest

from unittest.mock import patch

from skilltest.adapters.rate_limit import (
    RequestRateLimiter,
    get_provider_rate_limiter,
)


@pytest.mark.parametrize(
    "interval",
    [-1, True, False, float("inf"), float("-inf"), float("nan"), "5"],
)
def test_rejects_invalid_intervals(interval):
    with pytest.raises(ValueError, match="interval"):
        RequestRateLimiter(interval)


def test_zero_interval_does_not_sleep():
    limiter = RequestRateLimiter(0)

    with patch("skilltest.adapters.rate_limit.time.sleep") as mock_sleep:
        limiter.wait()

    mock_sleep.assert_not_called()


def test_waits_when_next_request_is_not_yet_allowed():
    limiter = RequestRateLimiter(5)
    limiter._next_request_at = 15

    with (
        patch(
            "skilltest.adapters.rate_limit.time.monotonic",
            side_effect=[10, 10],
        ),
        patch("skilltest.adapters.rate_limit.time.sleep") as mock_sleep,
    ):
        limiter.wait()

    mock_sleep.assert_called_once_with(5)


def test_provider_limiter_is_shared(monkeypatch):
    monkeypatch.setenv("TAMESHI_GEMINI_REQUEST_INTERVAL", "5")

    with patch(
        "skilltest.adapters.rate_limit._provider_limiters",
        {},
    ):
        first = get_provider_rate_limiter("gemini")
        second = get_provider_rate_limiter("GEMINI")

    assert first is second
    assert first.interval == 5


def test_provider_limiter_defaults_to_zero(monkeypatch):
    monkeypatch.delenv(
        "TAMESHI_GROQ_REQUEST_INTERVAL",
        raising=False,
    )

    with patch(
        "skilltest.adapters.rate_limit._provider_limiters",
        {},
    ):
        limiter = get_provider_rate_limiter("groq")

    assert limiter.interval == 0


@pytest.mark.parametrize("value", ["-1", "inf", "nan", "invalid"])
def test_provider_limiter_rejects_invalid_configuration(
    monkeypatch,
    value,
):
    monkeypatch.setenv("TAMESHI_OPENAI_REQUEST_INTERVAL", value)

    with patch(
        "skilltest.adapters.rate_limit._provider_limiters",
        {},
    ):
        with pytest.raises(ValueError, match="TAMESHI_OPENAI_REQUEST_INTERVAL"):
            get_provider_rate_limiter("openai")


def test_different_providers_have_independent_limiters(monkeypatch):
    monkeypatch.setenv("TAMESHI_GEMINI_REQUEST_INTERVAL", "5")
    monkeypatch.setenv("TAMESHI_GROQ_REQUEST_INTERVAL", "2")

    with patch(
        "skilltest.adapters.rate_limit._provider_limiters",
        {},
    ):
        gemini = get_provider_rate_limiter("gemini")
        groq = get_provider_rate_limiter("groq")

    assert gemini is not groq
    assert gemini.interval == 5
    assert groq.interval == 2
