
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from skilltest.adapters.base import AgentTask
from skilltest.adapters.openai import (
    OpenAIAdapter,
    classify_openai_error,
    convert_tools_to_openai,
)


def test_openai_adapter_requires_api_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        OpenAIAdapter()


def test_openai_adapter_initializes(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    with patch("skilltest.adapters.openai.OpenAI") as mock_openai:
        adapter = OpenAIAdapter()

        mock_openai.assert_called_once()

        kwargs = mock_openai.call_args.kwargs
        assert kwargs["api_key"] == "test-key"
        assert kwargs["max_retries"] == 0
        assert adapter.model == "gpt-4o-mini"
        assert adapter.max_tool_calls == 10


def test_openai_adapter_handles_api_error(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    with patch("skilltest.adapters.openai.OpenAI") as mock_openai:
        mock_client = MagicMock()
        mock_openai.return_value = mock_client

        mock_client.chat.completions.create.side_effect = Exception(
            "Simulated API failure"
        )

        adapter = OpenAIAdapter()

        result = adapter.run(
            AgentTask(
                prompt="Test prompt",
                workspace=Path("."),
            )
        )

        assert result.success is False
        assert result.error is not None
        assert result.failure_category == "agent_error"


def test_openai_adapter_lists_models(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    with patch("skilltest.adapters.openai.OpenAI") as mock_openai:
        mock_client = MagicMock()
        mock_openai.return_value = mock_client

        mock_client.models.list.return_value.data = [
            MagicMock(id="model-b"),
            MagicMock(id="model-a"),
        ]

        adapter = OpenAIAdapter()

        assert adapter.list_models() == ["model-a", "model-b"]


def test_convert_tools_to_openai():
    tools = convert_tools_to_openai()

    assert tools
    assert all(tool["type"] == "function" for tool in tools)
    assert all("parameters" in tool["function"] for tool in tools)


def test_classify_openai_timeout():
    assert classify_openai_error(
        TimeoutError("timed out")
    ) == "timeout"


def test_classify_openai_invalid_tool():
    assert classify_openai_error(
        Exception("Unknown tool name: invalid_tool")
    ) == "invalid_tool_name"


def test_classify_openai_unknown_error():
    assert classify_openai_error(
        Exception("Unexpected failure")
    ) == "agent_error"

def test_openai_adapter_accepts_custom_tool_call_limit(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    with patch("skilltest.adapters.openai.OpenAI"):
        adapter = OpenAIAdapter(max_tool_calls=25)

        assert adapter.max_tool_calls == 25


def test_openai_adapter_accepts_zero_tool_call_limit(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    with patch("skilltest.adapters.openai.OpenAI"):
        adapter = OpenAIAdapter(max_tool_calls=0)

        assert adapter.max_tool_calls == 0


def test_openai_adapter_rejects_negative_tool_call_limit(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    with pytest.raises(ValueError, match="max_tool_calls must be a non-negative integer"):
        OpenAIAdapter(max_tool_calls=-1)

@pytest.mark.parametrize("max_tool_calls", [True, False, 1.5, "3"])
def test_openaiadapter_rejects_invalid_max_tool_calls(
    monkeypatch, max_tool_calls
):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    with pytest.raises(ValueError, match="max_tool_calls"):
        OpenAIAdapter(max_tool_calls=max_tool_calls)

