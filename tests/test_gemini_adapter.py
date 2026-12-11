from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest
from skilltest.adapters.base import AgentTask
from skilltest.adapters.gemini import GeminiAdapter


def test_gemini_adapter_initializes(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    with patch("skilltest.adapters.gemini.genai.Client") as mock_client:
        adapter = GeminiAdapter()

        mock_client.assert_called_once()

        kwargs = mock_client.call_args.kwargs
        assert kwargs["api_key"] == "test-key"
        assert kwargs["http_options"].retry_options.attempts == 1

        assert adapter.model is not None


def test_gemini_adapter_handles_api_error(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    with patch(
        "skilltest.adapters.gemini.genai.Client"
    ) as mock_client_class:
        mock_client = MagicMock()
        mock_client_class.return_value = mock_client

        mock_client.models.generate_content.side_effect = Exception(
            "Simulated API failure"
        )

        adapter = GeminiAdapter()

        result = adapter.run(
            AgentTask(
                prompt="Test prompt",
                workspace=Path("."),
            )
        )

        assert result.success is False
        assert result.error is not None

def test_gemini_adapter_default_max_tool_calls(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    with patch("skilltest.adapters.gemini.genai.Client"):
        adapter = GeminiAdapter()

    assert adapter.max_tool_calls == 10


def test_gemini_adapter_custom_max_tool_calls(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    with patch("skilltest.adapters.gemini.genai.Client"):
        adapter = GeminiAdapter(max_tool_calls=25)

    assert adapter.max_tool_calls == 25


def test_gemini_adapter_zero_max_tool_calls(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    with patch("skilltest.adapters.gemini.genai.Client"):
        adapter = GeminiAdapter(max_tool_calls=0)

    assert adapter.max_tool_calls == 0


def test_gemini_adapter_rejects_negative_max_tool_calls(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    with patch("skilltest.adapters.gemini.genai.Client"):
        with pytest.raises(
            ValueError,
            match="max_tool_calls must be a non-negative integer",
        ):
            GeminiAdapter(max_tool_calls=-1)

@pytest.mark.parametrize("max_tool_calls", [True, False, 1.5, "3"])
def test_geminiadapter_rejects_invalid_max_tool_calls(
    monkeypatch, max_tool_calls
):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    with pytest.raises(ValueError, match="max_tool_calls"):
        GeminiAdapter(max_tool_calls=max_tool_calls)

