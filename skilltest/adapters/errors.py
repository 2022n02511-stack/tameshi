"""Shared error categories and safe error messages for agent adapters."""

ERROR_MESSAGES = {
    "authentication_error": "Provider authentication failed. Check the configured API key.",
    "configuration_error": "The provider or adapter configuration is invalid.",
    "timeout": "The provider request timed out.",
    "rate_limit": "The provider rate limit was reached. Try again later.",
    "connection_error": "Could not connect to the provider.",
    "server_error": "The provider encountered a server error.",
    "provider_api_error": "The provider rejected the request.",
    "invalid_tool_name": "The model requested a tool that is not available.",
    "malformed_tool_call": "The model returned invalid tool arguments.",
    "tool_execution_error": "The requested tool could not be executed.",
    "empty_response": "The model returned an empty response.",
    "agent_error": "The agent encountered an unexpected error.",
}


def classify_common_error(error):
    """Classify errors that do not require provider-specific SDK knowledge."""
    message = str(error).lower()

    if ("api_key" in message or "api key" in message or "api_key" in message.replace("_", "_")) and any(
        marker in message
        for marker in ("not set", "missing", "not configured", "required")
    ):
        return "configuration_error"

    if isinstance(error, TimeoutError) or "timeout" in message or "timed out" in message:
        return "timeout"

    if isinstance(error, ConnectionError):
        return "connection_error"

    if (
        "unknown tool" in message
        or "invalid tool" in message
        or "not in request.tools" in message
        or "attempted to call tool" in message
    ):
        return "invalid_tool_name"

    if (
        "malformed tool call" in message
        or "failed to parse tool call" in message
        or "tool_use_failed" in message
        or "tool input" in message
        or "tool arguments" in message
    ):
        return "malformed_tool_call"

    return "agent_error"


def safe_error_message(category):
    """Return a stable user-facing message without provider internals."""
    return ERROR_MESSAGES.get(
        category,
        ERROR_MESSAGES["agent_error"],
    )

def safe_exception_message(error):
    """Format expected local errors while sanitizing unexpected failures."""
    category = classify_common_error(error)

    if category != "agent_error":
        return safe_error_message(category)

    if isinstance(error, (ValueError, OSError)):
        return str(error)

    return safe_error_message("agent_error")


def safe_tool_error_message(error):
    """Format tool failures without exposing unexpected exception details."""
    category = classify_common_error(error)

    if category == "invalid_tool_name":
        return "Unknown tool name or tool not allowed."

    if category == "malformed_tool_call":
        return "The tool call contains invalid arguments."

    if isinstance(
        error,
        (ValueError, FileNotFoundError, NotADirectoryError, IsADirectoryError, PermissionError),
    ):
        return str(error)

    return ERROR_MESSAGES["tool_execution_error"]
