import os
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(os.environ["SKILLTEST_WORKSPACE"])))

from retry_utils import retry_call


def test_returns_result_on_first_success():
    function = Mock(return_value="success")

    assert retry_call(function) == "success"
    assert function.call_count == 1


def test_retries_until_success():
    function = Mock(
        side_effect=[
            ValueError("temporary"),
            ValueError("temporary"),
            "success",
        ]
    )

    assert retry_call(function, max_attempts=3) == "success"
    assert function.call_count == 3


def test_raises_last_exception_after_attempt_limit():
    function = Mock(side_effect=ValueError("failed"))

    with pytest.raises(ValueError, match="failed"):
        retry_call(function, max_attempts=3)

    assert function.call_count == 3


def test_does_not_retry_unlisted_exception():
    function = Mock(side_effect=TypeError("not retryable"))

    with pytest.raises(TypeError, match="not retryable"):
        retry_call(function, max_attempts=3, exceptions=(ValueError,))

    assert function.call_count == 1


def test_retries_only_configured_exception_types():
    function = Mock(
        side_effect=[
            ValueError("temporary"),
            "success",
        ]
    )

    assert retry_call(function, max_attempts=3, exceptions=(ValueError,)) == "success"
    assert function.call_count == 2


def test_single_attempt():
    function = Mock(side_effect=ValueError("failed"))

    with pytest.raises(ValueError):
        retry_call(function, max_attempts=1)

    assert function.call_count == 1


@pytest.mark.parametrize("attempts", [0, -1, -5])
def test_rejects_non_positive_attempt_count(attempts):
    with pytest.raises(ValueError):
        retry_call(lambda: "success", max_attempts=attempts)


@pytest.mark.parametrize("attempts", [None, "3", 1.5, True, False])
def test_rejects_invalid_attempt_count_type(attempts):
    with pytest.raises(TypeError):
        retry_call(lambda: "success", max_attempts=attempts)


def test_function_exception_is_not_silently_swallowed():
    function = Mock(side_effect=RuntimeError("unexpected"))

    with pytest.raises(RuntimeError, match="unexpected"):
        retry_call(function, exceptions=(ValueError,))

    assert function.call_count == 1