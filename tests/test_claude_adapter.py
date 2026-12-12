
import pytest
from unittest.mock import patch

from skilltest.adapters.claude import (
    ClaudeAdapter,
    classify_claude_error,
    convert_tools_to_claude,
)


def test_claude_adapter_requires_api_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        ClaudeAdapter()


def test_claude_adapter_initializes(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

    with patch(
        "skilltest.adapters.claude.anthropic.Anthropic"
    ) as mock_anthropic:
        adapter = ClaudeAdapter()

    mock_anthropic.assert_called_once()

    kwargs = mock_anthropic.call_args.kwargs
    assert kwargs["api_key"] == "test-key"
    assert kwargs["max_retries"] == 0

    assert adapter.model == "claude-sonnet-4-5"


def test_claude_adapter_custom_max_tool_calls(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

    with patch("skilltest.adapters.claude.anthropic.Anthropic"):
        adapter = ClaudeAdapter(max_tool_calls=25)

    assert adapter.max_tool_calls == 25


def test_claude_adapter_zero_max_tool_calls(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

    with patch("skilltest.adapters.claude.anthropic.Anthropic"):
        adapter = ClaudeAdapter(max_tool_calls=0)

    assert adapter.max_tool_calls == 0


def test_claude_adapter_rejects_negative_max_tool_calls(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

    with patch("skilltest.adapters.claude.anthropic.Anthropic"):
        with pytest.raises(
            ValueError,
            match="max_tool_calls must be a non-negative integer",
        ):
            ClaudeAdapter(max_tool_calls=-1)


def test_convert_tools_to_claude():
    tools = convert_tools_to_claude()

    assert tools
    assert all("name" in tool for tool in tools)
    assert all("input_schema" in tool for tool in tools)

    read_file = next(
        tool for tool in tools
        if tool["name"] == "read_file"
    )

    assert read_file["input_schema"]["type"] == "object"
    assert "path" in read_file["input_schema"]["required"]


def test_classify_claude_timeout():
    import anthropic

    error = anthropic.APITimeoutError(request=None)

    assert classify_claude_error(error) == "timeout"


def test_classify_claude_connection_error():
    import anthropic

    error = anthropic.APIConnectionError(request=None)

    assert classify_claude_error(error) == "connection_error"


def test_classify_claude_unknown_error():
    error = RuntimeError("Something unexpected happened")

    assert classify_claude_error(error) == "agent_error"

@pytest.mark.parametrize("max_tool_calls", [True, False, 1.5, "3"])
def test_claudeadapter_rejects_invalid_max_tool_calls(
    monkeypatch, max_tool_calls
):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

    with pytest.raises(ValueError, match="max_tool_calls"):
        ClaudeAdapter(max_tool_calls=max_tool_calls)

