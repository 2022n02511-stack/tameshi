import pytest

from skilltest.cli_errors import format_cli_error, handle_cli_exception


@pytest.mark.parametrize(
    "error,expected",
    [
        (TimeoutError("provider timeout"), "The provider request timed out."),
        (ConnectionError("connection failed"), "Could not connect to the provider."),
        (ValueError("Invalid task configuration"), "Invalid task configuration"),
        (FileNotFoundError("Task directory missing"), "Task directory missing"),
    ],
)
def test_format_cli_error(error, expected):
    assert format_cli_error(error) == expected


def test_unexpected_error_is_sanitized():
    message = format_cli_error(RuntimeError("internal provider details"))

    assert message == (
        "An unexpected error occurred. "
        "Re-run with --debug for details."
    )
    assert "internal provider details" not in message


def test_handle_cli_exception_without_debug(capsys):
    result = handle_cli_exception(
        RuntimeError("sensitive internal details"),
        command="tameshi",
    )

    captured = capsys.readouterr()

    assert result == 1
    assert "tameshi: error:" in captured.err
    assert "Re-run with --debug" in captured.err
    assert "sensitive internal details" not in captured.err
    assert "Traceback" not in captured.err


def test_handle_cli_exception_with_debug(capsys):
    try:
        raise RuntimeError("debug details")
    except RuntimeError as error:
        result = handle_cli_exception(error, debug=True)

    captured = capsys.readouterr()

    assert result == 1
    assert "Traceback" in captured.err
    assert "RuntimeError: debug details" in captured.err
