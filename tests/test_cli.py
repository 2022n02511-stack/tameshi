
import sys
from unittest.mock import MagicMock

import pytest

import skilltest.cli as cli


@pytest.mark.parametrize(
    "provider,class_name",
    [
        ("groq", "GroqAdapter"),
        ("gemini", "GeminiAdapter"),
        ("openai", "OpenAIAdapter"),
        ("claude", "ClaudeAdapter"),
        ("mistral", "MistralAdapter"),
    ],
)
def test_cli_selects_provider_and_passes_tool_limit(
    monkeypatch,
    provider,
    class_name,
):
    fake_adapter = MagicMock()
    fake_adapter.list_models.return_value = ["test-model"]

    adapter_class = MagicMock(return_value=fake_adapter)
    monkeypatch.setattr(cli, class_name, adapter_class)

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi",
            "--provider",
            provider,
            "--max-tool-calls",
            "17",
            "--list-models",
        ],
    )

    cli.main()

    adapter_class.assert_called_once_with(max_tool_calls=17)
    fake_adapter.list_models.assert_called_once()


def test_cli_rejects_negative_tool_call_limit(monkeypatch):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi",
            "--provider",
            "groq",
            "--max-tool-calls",
            "-1",
        ],
    )

    with pytest.raises(SystemExit) as exc:
        cli.main()

    assert exc.value.code == 2


def test_cli_accepts_zero_tool_call_limit(monkeypatch):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi",
            "--provider",
            "groq",
            "--max-tool-calls",
            "0",
            "--list-models",
        ],
    )

    fake_adapter = MagicMock()
    fake_adapter.list_models.return_value = []

    adapter_class = MagicMock(return_value=fake_adapter)
    monkeypatch.setattr(cli, "GroqAdapter", adapter_class)

    cli.main()

    adapter_class.assert_called_once_with(max_tool_calls=0)


def test_cli_version(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["tameshi", "--version"])

    with pytest.raises(SystemExit) as exc:
        cli.main()

    assert exc.value.code == 0
    assert "tameshi" in capsys.readouterr().out


def test_cli_help_mentions_all_providers(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["tameshi", "--help"])

    with pytest.raises(SystemExit) as exc:
        cli.main()

    assert exc.value.code == 0

    output = capsys.readouterr().out

    for provider in ["groq", "gemini", "openai", "claude", "mistral"]:
        assert provider in output
