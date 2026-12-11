import pytest

from skilltest.adapters.errors import (
    ERROR_MESSAGES,
    classify_common_error,
    safe_error_message,
    safe_tool_error_message,
)


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (TimeoutError("request timed out"), "timeout"),
        (RuntimeError("operation timeout"), "timeout"),
        (ConnectionError("connection refused"), "connection_error"),
        (ValueError("Unknown tool: invalid_tool"), "invalid_tool_name"),
        (ValueError("Tool not in request.tools"), "invalid_tool_name"),
        (ValueError("Malformed tool call arguments"), "malformed_tool_call"),
        (ValueError("tool_use_failed"), "malformed_tool_call"),
        (RuntimeError("unexpected failure"), "agent_error"),
        (RuntimeError("GROQ_API_KEY environment variable is not set"), "configuration_error"),
        (RuntimeError("API key is required but missing"), "configuration_error"),
    ],
)
def test_classify_common_error(error, expected):
    assert classify_common_error(error) == expected


def test_safe_error_message_does_not_expose_exception_details():
    secret_error = "API key sk-secret-value was rejected"

    message = safe_error_message("provider_api_error")

    assert message == ERROR_MESSAGES["provider_api_error"]
    assert secret_error not in message


def test_unknown_category_uses_generic_message():
    assert safe_error_message("unknown_category") == ERROR_MESSAGES["agent_error"]


def test_all_error_categories_have_messages():
    expected = {
        "authentication_error",
        "configuration_error",
        "timeout",
        "rate_limit",
        "connection_error",
        "server_error",
        "provider_api_error",
        "invalid_tool_name",
        "malformed_tool_call",
        "tool_execution_error",
        "empty_response",
        "agent_error",
    }

    assert expected == set(ERROR_MESSAGES)


def test_safe_tool_error_preserves_clear_unknown_tool_message():
    assert safe_tool_error_message(
        ValueError("Unknown tool name: private_tool")
    ) == "Unknown tool name or tool not allowed."


def test_safe_tool_error_preserves_validation_message():
    assert safe_tool_error_message(
        ValueError("Access outside workspace is not allowed")
    ) == "Access outside workspace is not allowed"


def test_safe_tool_error_hides_unexpected_exception_details():
    error = RuntimeError("API key sk-secret-value leaked")

    message = safe_tool_error_message(error)

    assert message == ERROR_MESSAGES["tool_execution_error"]
    assert "sk-secret-value" not in message
