from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest
from skilltest.adapters.base import AgentTask
from skilltest.adapters.groq import GroqAdapter


def test_groq_adapter_initializes(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    with patch("skilltest.adapters.groq.OpenAI") as mock_openai:
        adapter = GroqAdapter()

        mock_openai.assert_called_once()
        assert adapter.model is not None


def test_groq_adapter_handles_api_error(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    with patch("skilltest.adapters.groq.OpenAI") as mock_openai:
        mock_client = MagicMock()
        mock_openai.return_value = mock_client

        mock_client.chat.completions.create.side_effect = Exception(
            "Simulated API failure"
        )

        adapter = GroqAdapter()

        result = adapter.run(
            AgentTask(
                prompt="Test prompt",
                workspace=Path("."),
            )
        )

        assert result.success is False
        assert result.error is not None

def test_groq_adapter_default_max_tool_calls(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    with patch("skilltest.adapters.groq.OpenAI"):
        adapter = GroqAdapter()

    assert adapter.max_tool_calls == 10


def test_groq_adapter_custom_max_tool_calls(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    with patch("skilltest.adapters.groq.OpenAI"):
        adapter = GroqAdapter(max_tool_calls=25)

    assert adapter.max_tool_calls == 25


def test_groq_adapter_zero_max_tool_calls(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    with patch("skilltest.adapters.groq.OpenAI"):
        adapter = GroqAdapter(max_tool_calls=0)

    assert adapter.max_tool_calls == 0


def test_groq_adapter_rejects_negative_max_tool_calls(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    with patch("skilltest.adapters.groq.OpenAI"):
        with pytest.raises(
            ValueError,
            match="max_tool_calls must be a non-negative integer",
        ):
            GroqAdapter(max_tool_calls=-1)

@pytest.mark.parametrize("max_tool_calls", [True, False, 1.5, "3"])
def test_groqadapter_rejects_invalid_max_tool_calls(
    monkeypatch, max_tool_calls
):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    with pytest.raises(ValueError, match="max_tool_calls"):
        GroqAdapter(max_tool_calls=max_tool_calls)

