from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from skilltest.adapters.base import AgentTask
from skilltest.adapters.mistral import (
    MistralAdapter,
    classify_mistral_error,
    convert_tools_to_mistral,
)


def make_response(message, usage=None):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(message=message)
        ],
        usage=usage,
    )


def make_tool_call(name, arguments, call_id="call-1"):
    return SimpleNamespace(
        id=call_id,
        function=SimpleNamespace(
            name=name,
            arguments=arguments,
        ),
    )


def make_message(content=None, tool_calls=None):
    return SimpleNamespace(
        content=content,
        tool_calls=tool_calls or [],
        model_dump=lambda **kwargs: {
            "role": "assistant",
            "content": content,
            "tool_calls": [],
        },
    )


def make_adapter(monkeypatch, max_tool_calls=10):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-key")

    with patch("skilltest.adapters.mistral.Mistral") as mock_mistral:
        adapter = MistralAdapter(max_tool_calls=max_tool_calls)

    return adapter, mock_mistral


def test_mistral_adapter_requires_api_key(monkeypatch):
    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)

    with pytest.raises(RuntimeError, match="MISTRAL_API_KEY"):
        MistralAdapter()


def test_mistral_adapter_initializes(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-key")

    with patch("skilltest.adapters.mistral.Mistral") as mock_mistral:
        adapter = MistralAdapter()

    mock_mistral.assert_called_once()

    kwargs = mock_mistral.call_args.kwargs
    assert kwargs["api_key"] == "test-key"
    assert kwargs["retry_config"].strategy == "none"
    assert adapter.model == "mistral-small-latest"
    assert adapter.max_tool_calls == 10


def test_mistral_adapter_accepts_custom_settings(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-key")

    with patch("skilltest.adapters.mistral.Mistral"):
        adapter = MistralAdapter(
            model="custom-model",
            max_tool_calls=25,
        )

    assert adapter.model == "custom-model"
    assert adapter.max_tool_calls == 25


def test_mistral_adapter_accepts_zero_tool_calls(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-key")

    with patch("skilltest.adapters.mistral.Mistral"):
        adapter = MistralAdapter(max_tool_calls=0)

    assert adapter.max_tool_calls == 0


def test_mistral_adapter_rejects_negative_tool_calls(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-key")

    with pytest.raises(ValueError, match="max_tool_calls must be a non-negative integer"):
        MistralAdapter(max_tool_calls=-1)


def test_convert_tools_to_mistral():
    tools = convert_tools_to_mistral()

    assert tools
    assert all(tool["type"] == "function" for tool in tools)

    list_files = next(
        tool["function"]
        for tool in tools
        if tool["function"]["name"] == "list_files"
    )

    assert list_files["parameters"]["type"] == "object"
    assert "path" in list_files["parameters"]["properties"]


def test_mistral_adapter_lists_models(monkeypatch):
    adapter, _ = make_adapter(monkeypatch)

    adapter.client = MagicMock()
    adapter.client.models.list.return_value = SimpleNamespace(
        data=[
            SimpleNamespace(id="model-b"),
            SimpleNamespace(id="model-a"),
        ]
    )

    assert adapter.list_models() == ["model-a", "model-b"]


def test_classify_mistral_timeout():
    assert classify_mistral_error(
        TimeoutError("request timed out")
    ) == "timeout"


def test_classify_mistral_invalid_tool():
    assert classify_mistral_error(
        ValueError("Unknown tool: invalid_tool")
    ) == "invalid_tool_name"


def test_classify_mistral_malformed_tool_call():
    assert classify_mistral_error(
        ValueError("Malformed tool call arguments")
    ) == "malformed_tool_call"


def test_classify_mistral_provider_error():
    error = type(
        "APIConnectionError",
        (Exception,),
        {"__module__": "mistralai.exceptions"},
    )("connection failed")

    assert classify_mistral_error(error) == "provider_api_error"


def test_classify_mistral_unknown_error():
    assert classify_mistral_error(
        ValueError("something unexpected")
    ) == "agent_error"


def test_mistral_run_returns_final_response(monkeypatch, tmp_path):
    adapter, _ = make_adapter(monkeypatch)
    adapter.client = MagicMock()

    adapter.client.chat.complete.return_value = make_response(
        make_message(content="Task completed")
    )

    result = adapter.run(
        AgentTask(prompt="Do the task", workspace=tmp_path)
    )

    assert result.success is True
    assert result.response == "Task completed"
    assert result.tool_calls == []
    assert adapter.client.chat.complete.call_count == 1


def test_mistral_run_executes_tool_call(monkeypatch, tmp_path):
    adapter, _ = make_adapter(monkeypatch, max_tool_calls=1)
    adapter.client = MagicMock()

    tool_response = make_response(
        make_message(
            tool_calls=[
                make_tool_call(
                    "list_files",
                    '{"path": "."}',
                )
            ]
        )
    )

    final_response = make_response(
        make_message(content="Files listed")
    )

    adapter.client.chat.complete.side_effect = [
        tool_response,
        final_response,
    ]

    with patch(
        "skilltest.adapters.mistral.execute_registered_tool",
        return_value=["example.py"],
    ) as execute_tool:
        result = adapter.run(
            AgentTask(prompt="List files", workspace=tmp_path)
        )

    execute_tool.assert_called_once_with(
        "list_files",
        {"path": "."},
        tmp_path,
        tool_profile="full",
    )

    assert result.success is True
    assert result.response == "Files listed"
    assert len(result.tool_calls) == 1
    assert result.tool_calls[0].success is True
    assert adapter.client.chat.complete.call_count == 2


def test_mistral_run_respects_zero_tool_call_limit(
    monkeypatch,
    tmp_path,
):
    adapter, _ = make_adapter(monkeypatch, max_tool_calls=0)
    adapter.client = MagicMock()

    adapter.client.chat.complete.return_value = make_response(
        make_message(content="Completed without tools")
    )

    with patch(
        "skilltest.adapters.mistral.execute_registered_tool"
    ) as execute_tool:
        result = adapter.run(
            AgentTask(prompt="Do the task", workspace=tmp_path)
        )

    execute_tool.assert_not_called()

    assert result.success is True
    assert result.response == "Completed without tools"
    assert result.tool_calls == []

    call_kwargs = adapter.client.chat.complete.call_args.kwargs
    assert "tools" not in call_kwargs


def test_mistral_run_rejects_unknown_tool(monkeypatch, tmp_path):
    adapter, _ = make_adapter(monkeypatch, max_tool_calls=1)
    adapter.client = MagicMock()

    adapter.client.chat.complete.side_effect = [
        make_response(
            make_message(
                tool_calls=[
                    make_tool_call(
                        "unknown_tool",
                        "{}",
                    )
                ]
            )
        ),
        make_response(make_message(content="Finished")),
    ]

    result = adapter.run(
        AgentTask(prompt="Do the task", workspace=tmp_path)
    )

    assert result.success is True
    assert len(result.tool_calls) == 1
    assert result.tool_calls[0].success is False
    assert "Unknown tool name" in result.tool_calls[0].error


def test_mistral_run_handles_provider_error(monkeypatch, tmp_path):
    adapter, _ = make_adapter(monkeypatch)
    adapter.client = MagicMock()

    adapter.client.chat.complete.side_effect = TimeoutError(
        "request timed out"
    )

    result = adapter.run(
        AgentTask(prompt="Do the task", workspace=tmp_path)
    )

    assert result.success is False
    assert result.failure_category == "timeout"
    assert "timed out" in result.error

@pytest.mark.parametrize("max_tool_calls", [True, False, 1.5, "3"])
def test_mistraladapter_rejects_invalid_max_tool_calls(
    monkeypatch, max_tool_calls
):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-key")

    with pytest.raises(ValueError, match="max_tool_calls"):
        MistralAdapter(max_tool_calls=max_tool_calls)

