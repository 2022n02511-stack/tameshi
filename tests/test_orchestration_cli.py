
from unittest.mock import patch

from skilltest.orchestration import cli
from skilltest.orchestration.analysis_runner import (
    AnalysisAgentExecution,
    AnalysisRunResult,
    run_analysis_agents,
)
import pytest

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


def test_run_parser_accepts_config_and_provider_limits():
    parser = cli.build_parser()

    args = parser.parse_args([
        "run",
        "--config", "agents.json",
        "--provider-limit", "groq=2",
        "--provider-limit", "openai=1",
    ])

    assert args.mode == "run"
    assert args.config == "agents.json"
    assert args.provider_limit == [
        ("groq", 2),
        ("openai", 1),
    ]


def test_run_command_loads_manifest_and_calls_runner(
    monkeypatch,
    tmp_path,
    capsys,
):
    manifest = object()
    calls = []

    monkeypatch.setattr(
        cli,
        "load_analysis_manifest",
        lambda path: manifest,
    )

    def fake_runner(manifest_arg, **kwargs):
        calls.append((manifest_arg, kwargs))

        return cli.AnalysisRunResult(
            run_id="test-run",
            results_dir=tmp_path / "results",
            agents=[
                cli.AnalysisAgentExecution(
                    agent_id="reviewer",
                    provider="groq",
                    model="test-model",
                    status="completed",
                    response="No issues found.",
                )
            ],
        )

    monkeypatch.setattr(
        cli,
        "run_analysis_agents",
        fake_runner,
    )

    with patch(
        "sys.argv",
        [
            "tameshi-agents",
            "run",
            "--config", "agents.json",
            "--runs-dir", str(tmp_path),
            "--provider-limit", "groq=2",
        ],
    ):
        result = cli.main()

    assert result == 0
    assert calls == [
        (
            manifest,
            {
                "output_dir": tmp_path,
                "provider_limits": {"groq": 2},
            },
        )
    ]

    output = capsys.readouterr().out
    assert "Analysis complete: 1 completed, 0 failed." in output
    assert "No issues found." in output


def test_run_command_returns_failure_when_agent_fails(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setattr(
        cli,
        "load_analysis_manifest",
        lambda path: object(),
    )

    monkeypatch.setattr(
        cli,
        "run_analysis_agents",
        lambda *args, **kwargs: cli.AnalysisRunResult(
            run_id="test-run",
            results_dir=tmp_path,
            agents=[
                cli.AnalysisAgentExecution(
                    agent_id="reviewer",
                    provider="groq",
                    model="test-model",
                    status="failed",
                    error="Provider error",
                )
            ],
        ),
    )

    with patch(
        "sys.argv",
        [
            "tameshi-agents",
            "run",
            "--config", "agents.json",
        ],
    ):
        result = cli.main()

    assert result == 1


def test_parse_provider_limit_rejects_invalid_values():
    import pytest

    with pytest.raises(
        cli.argparse.ArgumentTypeError,
    ):
        cli.parse_provider_limit("groq=0")

    with pytest.raises(
        cli.argparse.ArgumentTypeError,
    ):
        cli.parse_provider_limit("invalid")


def test_reports_parser_accepts_list_show_and_export():
    parser = cli.build_parser()

    list_args = parser.parse_args([
        "reports", "list",
        "--type", "analysis",
    ])
    assert list_args.mode == "reports"
    assert list_args.reports_command == "list"
    assert list_args.report_type == "analysis"

    show_args = parser.parse_args([
        "reports", "show", "latest",
        "--type", "orchestration",
    ])
    assert show_args.report_id == "latest"
    assert show_args.report_type == "orchestration"

    export_args = parser.parse_args([
        "reports", "export", "test-run",
        "--format", "html",
        "--output", "report.html",
    ])
    assert export_args.report_id == "test-run"
    assert export_args.format == "html"
    assert str(export_args.output) == "report.html"


def test_reports_list_filters_agent_reports(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(
        cli,
        "discover_reports",
        lambda runs_dir: [
            {
                "type": "analysis",
                "status": "completed",
                "id": "analysis-1",
                "timestamp": "2026-12-11",
            },
            {
                "type": "orchestration",
                "status": "failed",
                "id": "orchestration-1",
                "timestamp": "2026-12-10",
            },
            {
                "type": "benchmark_run",
                "status": "completed",
                "id": "benchmark-1",
                "timestamp": "2026-12-09",
            },
        ],
    )

    with patch(
        "sys.argv",
        [
            "tameshi-agents",
            "reports",
            "list",
            "--type", "analysis",
            "--runs-dir", str(tmp_path),
        ],
    ):
        result = cli.main()

    assert result == 0

    output = capsys.readouterr().out
    assert "analysis-1" in output
    assert "orchestration-1" not in output
    assert "benchmark-1" not in output


def test_reports_show_latest_analysis(monkeypatch, tmp_path):
    import json

    report_path = tmp_path / "summary.json"
    report_path.write_text(
        json.dumps({"report_type": "analysis"}),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        cli,
        "discover_reports",
        lambda runs_dir: [
            {
                "type": "analysis",
                "id": "analysis-1",
                "path": report_path,
            },
        ],
    )

    calls = []
    monkeypatch.setattr(
        cli,
        "display_analysis_report",
        lambda report: calls.append(report),
    )

    with patch(
        "sys.argv",
        [
            "tameshi-agents",
            "reports",
            "show",
            "latest",
            "--type", "analysis",
        ],
    ):
        result = cli.main()

    assert result == 0
    assert calls == [{"report_type": "analysis"}]


def test_reports_export_orchestration_html(monkeypatch, tmp_path, capsys):
    report_path = tmp_path / "report.json"
    report_path.write_text("{}", encoding="utf-8")

    output_path = tmp_path / "report.html"
    calls = []

    monkeypatch.setattr(
        cli,
        "discover_reports",
        lambda runs_dir: [
            {
                "type": "orchestration",
                "id": "orchestration-1",
                "path": report_path,
            },
        ],
    )

    def fake_exporter(path, output_path=None):
        calls.append((path, output_path))
        return tmp_path / "report.html"

    monkeypatch.setattr(
        cli,
        "export_orchestration_html",
        fake_exporter,
    )

    with patch(
        "sys.argv",
        [
            "tameshi-agents",
            "reports",
            "export",
            "orchestration-1",
            "--format", "html",
            "--output", str(output_path),
        ],
    ):
        result = cli.main()

    assert result == 0
    assert calls == [(report_path, output_path)]
    assert "Report exported:" in capsys.readouterr().out

def test_format_report_timestamp():
    from datetime import datetime

    timestamp = 1796990400
    expected = datetime.fromtimestamp(
        timestamp
    ).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")

    assert cli.format_report_timestamp(timestamp) == expected


def test_format_report_timestamp_iso_string():
    from datetime import datetime

    timestamp = "2026-12-11T12:00:00+00:00"
    expected = datetime.fromisoformat(
        timestamp
    ).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")

    assert cli.format_report_timestamp(timestamp) == expected


def test_format_report_timestamp_missing():
    assert cli.format_report_timestamp(None) == "-"

def test_reports_show_orchestration(tmp_path, monkeypatch):
    import json

    report_path = tmp_path / "orchestration.json"
    report_path.write_text(
        json.dumps({"report_type": "orchestration"}),
        encoding="utf-8",
    )

    report = {
        "type": "orchestration",
        "id": "orchestration-1",
        "path": str(report_path),
    }

    displayed = {}

    monkeypatch.setattr(
        cli,
        "discover_reports",
        lambda runs_dir: [report],
    )

    monkeypatch.setattr(
        cli,
        "display_orchestration_report",
        lambda data: displayed.update(data),
    )

    with patch(
        "sys.argv",
        [
            "tameshi-agents",
            "reports",
            "show",
            "orchestration-1",
            "--type",
            "orchestration",
        ],
    ):
        result = cli.main()

    assert result == 0
    assert displayed == {"report_type": "orchestration"}

@pytest.mark.parametrize(
    ("format_name", "exporter_name"),
    [
        ("json", "export_analysis_json"),
        ("html", "export_analysis_html"),
        ("txt", "export_analysis_txt"),
        ("csv", "export_analysis_csv"),
    ],
)
def test_reports_export_analysis_formats(
    format_name,
    exporter_name,
    monkeypatch,
    tmp_path,
    capsys,
):
    report_path = tmp_path / "analysis.json"
    report_path.write_text("{}", encoding="utf-8")

    output_path = tmp_path / f"analysis.{format_name}"
    calls = []

    monkeypatch.setattr(
        cli,
        "discover_reports",
        lambda runs_dir: [
            {
                "type": "analysis",
                "id": "analysis-1",
                "path": str(report_path),
            }
        ],
    )

    def fake_exporter(source, output_path=None):
        calls.append((source, output_path))
        return output_path


    monkeypatch.setattr(
        cli,
        exporter_name,
        fake_exporter,
    )

    with patch(
        "sys.argv",
        [
            "tameshi-agents",
            "reports",
            "export",
            "analysis-1",
            "--format",
            format_name,
            "--output",
            str(output_path),
        ],
    ):
        result = cli.main()

    assert result == 0
    assert calls == [(report_path, output_path)]
    assert "Report exported:" in capsys.readouterr().out

def test_reports_show_rejects_ambiguous_id(monkeypatch):
    import pytest

    monkeypatch.setattr(
        cli,
        "discover_reports",
        lambda runs_dir: [
            {"type": "analysis", "id": "duplicate-id", "path": "analysis.json"},
            {
                "type": "orchestration",
                "id": "duplicate-id",
                "path": "orchestration.json",
            },
        ],
    )

    with patch(
        "sys.argv",
        ["tameshi-agents", "reports", "show", "duplicate-id"],
    ):
        with pytest.raises(SystemExit) as exc:
            cli.main()

    assert exc.value.code == 2

def test_reports_show_rejects_missing_id(monkeypatch):
    import pytest

    monkeypatch.setattr(
        cli,
        "discover_reports",
        lambda runs_dir: [],
    )

    with patch(
        "sys.argv",
        ["tameshi-agents", "reports", "show", "missing-id"],
    ):
        with pytest.raises(SystemExit) as exc:
            cli.main()

    assert exc.value.code == 2

def test_reports_list_handles_empty_results(monkeypatch, capsys):
    monkeypatch.setattr(
        cli,
        "discover_reports",
        lambda runs_dir: [],
    )

    with patch(
        "sys.argv",
        ["tameshi-agents", "reports", "list"],
    ):
        result = cli.main()

    assert result == 0
    assert "No agent reports found." in capsys.readouterr().out

def test_reports_show_by_short_id(monkeypatch, tmp_path):
    import json

    report_path = tmp_path / "analysis.json"
    report_path.write_text(
        json.dumps({"report_type": "analysis"}),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        cli,
        "discover_reports",
        lambda _: [
            {
                "type": "analysis",
                "id": "analysis-123456",
                "path": str(report_path),
            },
            {
                "type": "orchestration",
                "id": "orchestration-789",
                "path": "unused.json",
            },
        ],
    )

    calls = []
    monkeypatch.setattr(
        cli,
        "display_analysis_report",
        lambda data: calls.append(data),
    )

    with patch(
        "sys.argv",
        ["tameshi-agents", "reports", "show", "analysis-123"],
    ):
        result = cli.main()

    assert result == 0
    assert calls == [{"report_type": "analysis"}]


def test_reports_show_by_position(monkeypatch, tmp_path):
    import json

    report_path = tmp_path / "orchestration.json"
    report_path.write_text(
        json.dumps({"report_type": "orchestration"}),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        cli,
        "discover_reports",
        lambda _: [
            {
                "type": "analysis",
                "id": "analysis-1",
                "path": "unused.json",
            },
            {
                "type": "orchestration",
                "id": "orchestration-2",
                "path": str(report_path),
            },
        ],
    )

    calls = []
    monkeypatch.setattr(
        cli,
        "display_orchestration_report",
        lambda data: calls.append(data),
    )

    with patch(
        "sys.argv",
        ["tameshi-agents", "reports", "show", "2"],
    ):
        result = cli.main()

    assert result == 0
    assert calls == [{"report_type": "orchestration"}]

def test_reports_export_by_short_id(monkeypatch, tmp_path):
    import json

    report_path = tmp_path / "analysis.json"
    report_path.write_text(
        json.dumps({"report_type": "analysis"}),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        cli,
        "discover_reports",
        lambda _: [
            {
                "type": "analysis",
                "id": "analysis-123456",
                "path": str(report_path),
            },
        ],
    )

    calls = []
    monkeypatch.setattr(
        cli,
        "export_analysis_json",
        lambda path, output_path=None: (
            calls.append((path, output_path)) or "exported.json"
        ),
    )

    with patch(
        "sys.argv",
        [
            "tameshi-agents",
            "reports",
            "export",
            "analysis-123",
            "--format",
            "json",
        ],
    ):
        result = cli.main()

    assert result == 0
    assert calls == [(report_path, None)]