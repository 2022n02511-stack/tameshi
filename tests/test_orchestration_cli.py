
from unittest.mock import patch

from skilltest.orchestration import cli


def test_compare_parser_accepts_filters():
    parser = cli.build_parser()

    args = parser.parse_args([
        "compare",
        "--provider", "groq",
        "--model", "test-model",
    ])

    assert args.mode == "compare"
    assert args.provider == "groq"
    assert args.model == "test-model"
    assert args.runs_dir is None


def test_compare_command_calls_display(monkeypatch, tmp_path):
    calls = []

    monkeypatch.setattr(
        cli,
        "display_comparison",
        lambda **kwargs: calls.append(kwargs),
    )

    with patch(
        "sys.argv",
        [
            "tameshi-agents",
            "compare",
            "--provider", "groq",
            "--runs-dir", str(tmp_path),
        ],
    ):
        result = cli.main()

    assert result == 0
    assert calls == [{
        "runs_dir": tmp_path,
        "provider": "groq",
        "model": None,
    }]


def test_compare_command_uses_default_runs_dir(monkeypatch):
    calls = []

    monkeypatch.setattr(
        cli,
        "display_comparison",
        lambda **kwargs: calls.append(kwargs),
    )

    monkeypatch.setattr(
        cli,
        "get_default_runs_dir",
        lambda: "/tmp/test-runs",
    )

    with patch(
        "sys.argv",
        ["tameshi-agents", "compare"],
    ):
        result = cli.main()

    assert result == 0
    assert calls[0]["runs_dir"] == "/tmp/test-runs"
