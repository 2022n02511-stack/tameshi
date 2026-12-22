import pytest
from skilltest.exceptions import ExperimentFailedError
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

def test_experiment_failed_error_shows_saved_artifact_path(tmp_path):
    experiment_file = tmp_path / "experiment.json"

    error = ExperimentFailedError(
        "Experiment encountered fatal or unexpected worker errors. "
        f"Partial results were saved to {experiment_file}"
    )

    message = format_cli_error(error)

    assert "Experiment encountered fatal" in message
    assert str(experiment_file) in message
    assert "unexpected error occurred" not in message.lower()


def test_experiment_failed_error_keeps_nonzero_exit_code(
    tmp_path,
    capsys,
):
    experiment_file = tmp_path / "experiment.json"

    error = ExperimentFailedError(
        f"Experiment failed. Partial results saved to {experiment_file}"
    )

    result = handle_cli_exception(error, command="tameshi")

    captured = capsys.readouterr()

    assert result == 1
    assert str(experiment_file) in captured.err
    assert "Traceback" not in captured.err