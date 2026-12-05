from pathlib import Path
from unittest.mock import MagicMock, patch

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