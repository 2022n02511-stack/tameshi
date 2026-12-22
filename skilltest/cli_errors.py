"""Shared user-facing error handling for Tameshi command-line tools."""

import traceback
from skilltest.exceptions import ExperimentFailedError
from skilltest.adapters.errors import (
    classify_common_error,
    safe_error_message,
)


EXPECTED_ERRORS = (
    ValueError,
    FileNotFoundError,
    FileExistsError,
    NotADirectoryError,
    IsADirectoryError,
    PermissionError,)


def format_cli_error(error):
    """Return a safe, readable CLI error message."""

    if isinstance(error, ExperimentFailedError):
        return str(error)

    category = classify_common_error(error)

    if category != "agent_error":
        return safe_error_message(category)

    if isinstance(error, EXPECTED_ERRORS):
        return str(error)

    return (
        "An unexpected error occurred. "
        "Re-run with --debug for details."
    )


def handle_cli_exception(error, debug=False, command="tameshi"):
    """Print an error safely and return the CLI failure exit code."""
    import sys

    if debug:
        traceback.print_exception(
            type(error),
            error,
            error.__traceback__,
            file=sys.stderr,
        )
    else:
        print(
            f"{command}: error: {format_cli_error(error)}",
            file=sys.stderr,
        )

    return 1
