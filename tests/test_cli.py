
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

def test_reports_show_benchmark_run(monkeypatch):
    report = {
        "id": "run-123",
        "type": "benchmark_run",
    }
    monkeypatch.setattr(cli, "discover_reports", lambda _: [report])
    display = MagicMock()
    monkeypatch.setattr(cli, "display_run_artifacts", display)

    monkeypatch.setattr(
        sys,
        "argv",
        ["tameshi", "reports", "show", "run-123", "--runs-dir", "/tmp/runs"],
    )

    cli.main()

    display.assert_called_once_with(
        runs_dir="/tmp/runs",
        run_id="run-123",
        full=False,
    )


def test_reports_show_benchmark_experiment(monkeypatch):
    report = {
        "id": "experiment-123",
        "type": "benchmark_experiment",
    }
    monkeypatch.setattr(cli, "discover_reports", lambda _: [report])
    display = MagicMock()
    monkeypatch.setattr(cli, "display_experiment_artifacts", display)

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi", "reports", "show", "experiment-123",
            "--runs-dir", "/tmp/runs", "--full",
        ],
    )

    cli.main()

    display.assert_called_once_with(
        runs_dir="/tmp/runs",
        experiment_id="experiment-123",
        full=True,
        summary_only=False,
    )

def test_reports_show_benchmark_experiment_summary_only(monkeypatch):
    report = {
        "id": "experiment-123",
        "type": "benchmark_experiment",
    }
    monkeypatch.setattr(cli, "discover_reports", lambda _: [report])

    display = MagicMock()
    monkeypatch.setattr(cli, "display_experiment_artifacts", display)

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi", "reports", "show", "experiment-123",
            "--runs-dir", "/tmp/runs", "--summary-only",
        ],
    )

    cli.main()

    display.assert_called_once_with(
        runs_dir="/tmp/runs",
        experiment_id="experiment-123",
        full=False,
        summary_only=True,
    )

def test_reports_show_unknown_id(monkeypatch):
    monkeypatch.setattr(cli, "discover_reports", lambda _: [])

    monkeypatch.setattr(
        sys,
        "argv",
        ["tameshi", "reports", "show", "missing"],
    )

    with pytest.raises(SystemExit) as exc:
        cli.main()

    assert exc.value.code == 2


def test_reports_show_ambiguous_id_requires_type(monkeypatch):
    reports = [
        {"id": "duplicate", "type": "benchmark_run"},
        {"id": "duplicate", "type": "benchmark_experiment"},
    ]
    monkeypatch.setattr(cli, "discover_reports", lambda _: reports)

    monkeypatch.setattr(
        sys,
        "argv",
        ["tameshi", "reports", "show", "duplicate"],
    )

    with pytest.raises(SystemExit) as exc:
        cli.main()

    assert exc.value.code == 2

def test_reports_export_benchmark_run(monkeypatch, capsys):
    export = MagicMock(return_value="/tmp/run.json")
    monkeypatch.setattr(cli, "export_individual_json_report", export)

    monkeypatch.setattr(
    cli,
    "discover_reports",
    lambda _: [
        {
            "id": "run-123",
            "type": "benchmark_run",
        }
    ],
    )

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi", "reports", "export", "run-123",
            "--type", "benchmark_run",
            "--format", "json",
            "--runs-dir", "/tmp/runs",
        ],
    )

    cli.main()

    export.assert_called_once_with(
        runs_dir="/tmp/runs",
        report_id="run-123",
        report_type="benchmark_run",
        output_path=None,
    )
    assert "/tmp/run.json" in capsys.readouterr().out


def test_reports_export_benchmark_run_csv(monkeypatch, capsys):
    export = MagicMock(return_value="/tmp/run.csv")
    monkeypatch.setattr(cli, "export_individual_csv_report", export)

    monkeypatch.setattr(
        cli,
        "discover_reports",
        lambda _: [
            {
                "id": "run-123",
                "type": "benchmark_run",
            }
        ],
    )

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi", "reports", "export", "run-123",
            "--type", "benchmark_run",
            "--format", "csv",
            "--runs-dir", "/tmp/runs",
        ],
    )

    cli.main()

    export.assert_called_once_with(
        runs_dir="/tmp/runs",
        report_id="run-123",
        report_type="benchmark_run",
        output_path=None,
    )
    assert "/tmp/run.csv" in capsys.readouterr().out


def test_reports_export_benchmark_run_txt(tmp_path, monkeypatch):
    calls = []

    def fake_exporter(**kwargs):
        calls.append(kwargs)
        return tmp_path / "run-123.txt"

    monkeypatch.setattr(
        cli,
        "export_individual_txt_report",
        fake_exporter,
    )
    monkeypatch.setattr(
        cli,
        "discover_reports",
        lambda _: [
            {"id": "run-123", "type": "benchmark_run"},
        ],
    )

    monkeypatch.setattr(
        sys,
        "argv",
        [
        "tameshi",
        "reports",
        "export",
        "run-123",
        "--type",
        "benchmark_run",
        "--format",
        "txt",
    ]
    )

    cli.main()

    assert calls == [
        {
            "runs_dir": str(cli.get_default_runs_dir()),
            "report_id": "run-123",
            "report_type": "benchmark_run",
            "output_path": None,
        },
    ]

def test_reports_export_benchmark_run_html(tmp_path, monkeypatch):
    calls = []

    def fake_exporter(**kwargs):
        calls.append(kwargs)
        return tmp_path / "run-123.html"

    monkeypatch.setattr(
        cli,
        "export_individual_html_report",
        fake_exporter,
    )
    monkeypatch.setattr(
        cli,
        "discover_reports",
        lambda _: [
            {"id": "run-123", "type": "benchmark_run"},
        ],
    )

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi",
            "reports",
            "export",
            "run-123",
            "--type",
            "benchmark_run",
            "--format",
            "html",
        ],
    )

    cli.main()

    assert calls == [
        {
            "runs_dir": str(cli.get_default_runs_dir()),
            "report_id": "run-123",
            "report_type": "benchmark_run",
            "output_path": None,
        },
    ]

def test_reports_export_archive(monkeypatch):
    export = MagicMock(return_value="/tmp/archive.json")
    monkeypatch.setattr(cli, "export_json_report", export)

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi", "reports", "export",
            "--type", "archive",
            "--format", "json",
            "--runs-dir", "/tmp/runs",
        ],
    )

    cli.main()

    export.assert_called_once_with(
        runs_dir="/tmp/runs",
        output_path=None,
    )


def test_reports_export_comparison(monkeypatch):
    export = MagicMock(return_value="/tmp/comparison.csv")
    monkeypatch.setattr(cli, "export_comparison_csv", export)

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi", "reports", "export",
            "--type", "comparison",
            "--format", "csv",
            "--runs-dir", "/tmp/runs",
        ],
    )

    cli.main()

    export.assert_called_once_with(
        runs_dir="/tmp/runs",
        output_path=None,
    )


def test_reports_export_rejects_unsupported_individual_format(monkeypatch):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi", "reports", "export", "run-123",
            "--type", "benchmark_run",
            "--format", "pdf",
        ],
    )

    with pytest.raises(SystemExit) as exc:
        cli.main()

    assert exc.value.code == 2


def test_reports_export_rejects_unsupported_comparison_format(monkeypatch):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi", "reports", "export",
            "--type", "comparison",
            "--format", "json",
        ],
    )

    with pytest.raises(SystemExit) as exc:
        cli.main()

    assert exc.value.code == 2    


def test_reports_export_individual_requires_id(monkeypatch):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi", "reports", "export",
            "--type", "benchmark_run",
            "--format", "json",
        ],
    )

    with pytest.raises(SystemExit) as exc:
        cli.main()

    assert exc.value.code == 2    

def test_cli_resolves_builtin_experiment_resources(
    monkeypatch,
    tmp_path,
):
    adapter = MagicMock()
    adapter.model = "mock-model"

    monkeypatch.setattr(
        cli,
        "GroqAdapter",
        MagicMock(return_value=adapter),
    )
    monkeypatch.setattr(
        cli,
        "load_task",
        lambda _: MagicMock(id="hello_world"),
    )
    monkeypatch.setattr(cli, "display_startup", MagicMock())

    run_experiment = MagicMock()
    monkeypatch.setattr(cli, "run_experiment", run_experiment)

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi",
            "--provider", "groq",
            "--experiment",
            "--skill", "python",
            "--control", "python",
            "--runs-dir", str(tmp_path / "runs"),
        ],
    )

    cli.main()

    kwargs = run_experiment.call_args.kwargs

    assert kwargs["skill_file"] == cli.resolve_skill_path("python")
    assert kwargs["control_file"] == cli.resolve_control_path("python")

def test_cli_colors_benchmark_outcomes(monkeypatch, tmp_path):
    adapter = MagicMock()
    adapter.model = "mock-model"

    monkeypatch.setattr(
        cli,
        "GroqAdapter",
        MagicMock(return_value=adapter),
    )
    monkeypatch.setattr(
        cli,
        "load_task",
        MagicMock(return_value=MagicMock(id="test-task")),
    )
    monkeypatch.setattr(cli, "display_startup", MagicMock())

    result = MagicMock(
        agent_success=True,
        evaluation_passed=False,
        evaluation_error=None,
        evaluation_output="Tests failed.",
        provider="groq",
        model="mock-model",
        workspace="/tmp/workspace",
        result_file="/tmp/result.json",
    )
    monkeypatch.setattr(cli, "run_task", MagicMock(return_value=result))

    console = MagicMock()
    monkeypatch.setattr(cli, "Console", MagicMock(return_value=console))

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi",
            "--provider", "groq",
            "--task", "buggy_calculator",
            "--runs-dir", str(tmp_path / "runs"),
        ],
    )

    cli.main()

    output = "\n".join(
        str(call.args[0])
        for call in console.print.call_args_list
        if call.args
    )

    assert "[green]True[/]" in output
    assert "[red]False[/]" in output

def test_cli_accepts_custom_experiment_resource_paths(
    monkeypatch,
    tmp_path,
):
    skill_file = tmp_path / "custom-skill.md"
    control_file = tmp_path / "custom-control.md"
    skill_file.write_text("# Custom skill", encoding="utf-8")
    control_file.write_text("# Custom control", encoding="utf-8")

    adapter = MagicMock()
    adapter.model = "mock-model"

    monkeypatch.setattr(
        cli,
        "GroqAdapter",
        MagicMock(return_value=adapter),
    )
    monkeypatch.setattr(
        cli,
        "load_task",
        lambda _: MagicMock(id="hello_world"),
    )
    monkeypatch.setattr(cli, "display_startup", MagicMock())

    run_experiment = MagicMock()
    monkeypatch.setattr(cli, "run_experiment", run_experiment)

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi",
            "--provider", "groq",
            "--experiment",
            "--skill", str(skill_file),
            "--control", str(control_file),
            "--runs-dir", str(tmp_path / "runs"),
        ],
    )

    cli.main()

    kwargs = run_experiment.call_args.kwargs

    assert kwargs["skill_file"] == skill_file.resolve()
    assert kwargs["control_file"] == control_file.resolve()


def test_cli_rejects_unknown_experiment_skill(monkeypatch):
    adapter_class = MagicMock()
    monkeypatch.setattr(cli, "GroqAdapter", adapter_class)

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi",
            "--provider", "groq",
            "--experiment",
            "--skill", "missing-skill",
            "--control", "python",
        ],
    )

    with pytest.raises(SystemExit) as exc:
        cli.main()

    assert exc.value.code == 2
    adapter_class.assert_not_called()

def test_cli_resolves_builtin_task_name(monkeypatch, tmp_path):
    adapter = MagicMock()
    adapter.model = "mock-model"

    monkeypatch.setattr(
        cli,
        "GroqAdapter",
        MagicMock(return_value=adapter),
    )

    load_task = MagicMock(return_value=MagicMock(id="buggy_calculator"))
    monkeypatch.setattr(cli, "load_task", load_task)
    monkeypatch.setattr(cli, "display_startup", MagicMock())
    monkeypatch.setattr(cli, "run_task", MagicMock())

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi",
            "--provider", "groq",
            "--task", "buggy_calculator",
            "--runs-dir", str(tmp_path / "runs"),
        ],
    )

    cli.main()

    assert load_task.call_args.args[0] == cli.resolve_task_path(
        "buggy_calculator"
    )


def test_cli_rejects_unknown_task_before_provider_initialization(
    monkeypatch,
):
    adapter_class = MagicMock()
    monkeypatch.setattr(cli, "GroqAdapter", adapter_class)

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi",
            "--provider", "groq",
            "--task", "missing-task",
        ],
    )

    with pytest.raises(SystemExit) as exc:
        cli.main()

    assert exc.value.code == 2
    adapter_class.assert_not_called()

def test_reports_show_benchmark_run_by_short_id(monkeypatch):
    reports = [
        {"id": "run-123456", "type": "benchmark_run"},
        {"id": "run-789012", "type": "benchmark_run"},
    ]
    monkeypatch.setattr(cli, "discover_reports", lambda _: reports)

    display = MagicMock()
    monkeypatch.setattr(cli, "display_run_artifacts", display)

    monkeypatch.setattr(
        sys,
        "argv",
        ["tameshi", "reports", "show", "run-123"],
    )

    cli.main()

    display.assert_called_once_with(
        runs_dir=str(cli.get_default_runs_dir()),
        run_id="run-123456",
        full=False,
    )


def test_reports_show_benchmark_run_by_position(monkeypatch):
    reports = [
        {"id": "run-111", "type": "benchmark_run"},
        {"id": "run-222", "type": "benchmark_run"},
    ]
    monkeypatch.setattr(cli, "discover_reports", lambda _: reports)

    display = MagicMock()
    monkeypatch.setattr(cli, "display_run_artifacts", display)

    monkeypatch.setattr(
        sys,
        "argv",
        ["tameshi", "reports", "show", "2"],
    )

    cli.main()

    display.assert_called_once_with(
        runs_dir=str(cli.get_default_runs_dir()),
        run_id="run-222",
        full=False,
    )    

@pytest.mark.parametrize(
    "report_id, report_type, reports",
    [
        (
            "unknown-id",
            "benchmark_run",
            [{"id": "run-123", "type": "benchmark_run"}],
        ),
        (
            "run-123",
            "benchmark_experiment",
            [{"id": "run-123", "type": "benchmark_run"}],
        ),
    ],
)
def test_reports_export_rejects_unknown_or_mismatched_report(
    monkeypatch, report_id, report_type, reports
):
    monkeypatch.setattr(cli, "discover_reports", lambda _: reports)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi", "reports", "export", report_id,
            "--type", report_type,
            "--format", "json",
        ],
    )

    with pytest.raises(SystemExit) as exc:
        cli.main()

    assert exc.value.code == 2


@pytest.mark.parametrize("report_type", ["archive", "comparison"])
def test_reports_export_bulk_rejects_report_id(monkeypatch, report_type):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi", "reports", "export", "some-id",
            "--type", report_type,
            "--format", "csv",
        ],
    )

    with pytest.raises(SystemExit) as exc:
        cli.main()

    assert exc.value.code == 2

def test_reports_list_shows_only_benchmark_reports(monkeypatch, capsys):
    reports = [
        {"id": "run-1", "type": "benchmark_run", "status": "completed"},
        {"id": "exp-1", "type": "benchmark_experiment", "status": "completed"},
        {"id": "analysis-1", "type": "analysis", "status": "completed"},
        {"id": "orch-1", "type": "orchestration", "status": "completed"},
    ]
    monkeypatch.setattr(cli, "discover_reports", lambda _: reports)
    monkeypatch.setattr(
        sys,
        "argv",
        ["tameshi", "reports", "list", "--runs-dir", "/tmp/runs"],
    )

    cli.main()

    output = capsys.readouterr().out
    assert "run-1" in output
    assert "exp-1" in output
    assert "analysis-1" not in output
    assert "orch-1" not in output
    assert "2 report(s) found." in output

@pytest.mark.parametrize(
    ("report_type", "expected_id", "unexpected_id"),
    [
        ("benchmark_run", "run-1", "exp-1"),
        ("benchmark_experiment", "exp-1", "run-1"),
    ],
)
def test_reports_list_filters_by_type(
    monkeypatch, capsys, report_type, expected_id, unexpected_id
):
    reports = [
        {"id": "run-1", "type": "benchmark_run", "status": "completed"},
        {"id": "exp-1", "type": "benchmark_experiment", "status": "completed"},
    ]
    monkeypatch.setattr(cli, "discover_reports", lambda _: reports)
    monkeypatch.setattr(
        sys,
        "argv",
        ["tameshi", "reports", "list", "--type", report_type],
    )

    cli.main()

    output = capsys.readouterr().out
    assert expected_id in output
    assert unexpected_id not in output
    assert "1 report(s) found." in output


@pytest.mark.parametrize(
    "verdict,inference_status,expected_exit",
    [
        ("helped", "estimated", 0),
        ("hurt", "estimated", 1),
        ("inconclusive", "estimated", 1),
        ("inconclusive", "insufficient_tasks", 1),
    ],
)
def test_check_skill_exit_code(
    monkeypatch,
    tmp_path,
    verdict,
    inference_status,
    expected_exit,
):
    fake_adapter = MagicMock()
    fake_adapter.model = "test-model"

    monkeypatch.setattr(
        cli,
        "GroqAdapter",
        MagicMock(return_value=fake_adapter),
    )
    monkeypatch.setattr(
        cli, "resolve_skill_path", lambda _: tmp_path / "SKILL.md"
    )
    monkeypatch.setattr(
        cli, "resolve_control_path", lambda _: tmp_path / "reference.md"
    )
    monkeypatch.setattr(
        cli, "resolve_task_path", lambda _: tmp_path
    )
    monkeypatch.setattr(
        cli, "load_task", lambda _: MagicMock(id="test-task")
    )
    monkeypatch.setattr(cli, "display_startup", MagicMock())

    experiment = {
        "experiment_id": "experiment-123",
        "status": "completed",
    }
    monkeypatch.setattr(
        cli,
        "run_experiment",
        MagicMock(return_value=experiment),
    )

    comparison = {
        "status": "available",
        "comparisons": {
            "skill_vs_control": {
                "verdict": verdict,
                "inference_status": inference_status,
                "effect_pp": 20.0,
                "ci_lower_pp": 5.0 if verdict == "helped" else None,
                "ci_upper_pp": 35.0 if verdict == "helped" else None,
                "contributing_tasks": 10,
                "matched_pairs": 30,
            },
        },
    }
    monkeypatch.setattr(
        cli,
        "build_statistical_comparison",
        lambda _: comparison,
    )

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi",
            "check-skill",
            "--skill", "my-skill",
            "--control", "python-reference",
            "--task", "test-task",
            "--provider", "groq",
            "--model", "test-model",
            "--runs-dir", str(tmp_path / "runs"),
        ],
    )

    assert cli.main() == expected_exit


def test_check_skill_uses_suite_experiment(
    monkeypatch,
    tmp_path,
):
    fake_adapter = MagicMock()
    fake_adapter.model = "test-model"

    monkeypatch.setattr(
        cli,
        "GroqAdapter",
        MagicMock(return_value=fake_adapter),
    )
    monkeypatch.setattr(
        cli, "resolve_skill_path", lambda _: tmp_path / "SKILL.md"
    )
    monkeypatch.setattr(
        cli, "resolve_control_path", lambda _: tmp_path / "reference.md"
    )

    suite_tasks = [MagicMock(), MagicMock()]
    monkeypatch.setattr(
        cli, "load_suite", lambda _: suite_tasks
    )
    monkeypatch.setattr(cli, "display_startup", MagicMock())

    experiment = {
        "experiment_id": "suite-experiment-123",
        "status": "completed",
    }
    run_suite = MagicMock(return_value=experiment)
    monkeypatch.setattr(cli, "run_suite_experiment", run_suite)

    monkeypatch.setattr(
        cli,
        "build_statistical_comparison",
        lambda _: {
            "status": "available",
            "comparisons": {
                "skill_vs_control": {
                    "verdict": "inconclusive",
                    "inference_status": "insufficient_tasks",
                    "contributing_tasks": 2,
                    "matched_pairs": 6,
                    "effect_pp": 0.0,
                    "ci_lower_pp": None,
                    "ci_upper_pp": None,
                },
            },
        },
    )

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi",
            "check-skill",
            "--skill", "my-skill",
            "--control", "python-reference",
            "--suite", "my-suite",
            "--provider", "groq",
            "--model", "test-model",
            "--repetitions", "3",
            "--parallel", "2",
            "--runs-dir", str(tmp_path / "runs"),
        ],
    )

    assert cli.main() == 1

    run_suite.assert_called_once()
    assert run_suite.call_args.kwargs["tasks"] == suite_tasks
    assert run_suite.call_args.kwargs["repetitions"] == 3
    assert run_suite.call_args.kwargs["parallel"] == 2
    assert run_suite.call_args.kwargs["provider"] == "groq"


def test_check_skill_passes_rate_limiter(
    monkeypatch,
    tmp_path,
):
    fake_adapter = MagicMock()
    fake_adapter.model = "test-model"

    adapter_class = MagicMock(return_value=fake_adapter)
    monkeypatch.setattr(cli, "GroqAdapter", adapter_class)

    limiter = MagicMock()
    limiter_factory = MagicMock(return_value=limiter)
    monkeypatch.setattr(
        cli.RequestRateLimiter,
        "from_rpm",
        limiter_factory,
    )

    monkeypatch.setattr(
        cli, "resolve_skill_path", lambda _: tmp_path / "SKILL.md"
    )
    monkeypatch.setattr(
        cli, "resolve_control_path", lambda _: tmp_path / "reference.md"
    )
    monkeypatch.setattr(
        cli, "resolve_task_path", lambda _: tmp_path
    )
    monkeypatch.setattr(
        cli, "load_task", lambda _: MagicMock(id="test-task")
    )
    monkeypatch.setattr(cli, "display_startup", MagicMock())

    experiment = {
        "experiment_id": "experiment-123",
        "status": "completed",
    }
    monkeypatch.setattr(
        cli, "run_experiment", MagicMock(return_value=experiment)
    )
    monkeypatch.setattr(
        cli,
        "build_statistical_comparison",
        lambda _: {
            "status": "available",
            "comparisons": {
                "skill_vs_control": {
                    "verdict": "inconclusive",
                    "inference_status": "insufficient_tasks",
                    "contributing_tasks": 1,
                    "matched_pairs": 3,
                    "effect_pp": 0.0,
                    "ci_lower_pp": None,
                    "ci_upper_pp": None,
                },
            },
        },
    )

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "tameshi",
            "check-skill",
            "--skill", "my-skill",
            "--control", "python-reference",
            "--task", "test-task",
            "--provider", "groq",
            "--model", "test-model",
            "--rate-limit",
            "--rate-limit-rpm", "5",
            "--runs-dir", str(tmp_path / "runs"),
        ],
    )

    assert cli.main() == 1

    limiter_factory.assert_called_once_with(5)
    assert adapter_class.call_args.kwargs["rate_limiter"] is limiter

def test_check_skill_does_not_enable_rate_limiter_by_default(
    monkeypatch, tmp_path
):
    fake_adapter = MagicMock()
    fake_adapter.model = "test-model"
    adapter_class = MagicMock(return_value=fake_adapter)
    monkeypatch.setattr(cli, "GroqAdapter", adapter_class)

    monkeypatch.setattr(cli, "resolve_skill_path", lambda _: tmp_path / "SKILL.md")
    monkeypatch.setattr(cli, "resolve_control_path", lambda _: tmp_path / "reference.md")
    monkeypatch.setattr(cli, "resolve_task_path", lambda _: tmp_path)
    monkeypatch.setattr(cli, "load_task", lambda _: MagicMock(id="test-task"))
    monkeypatch.setattr(cli, "display_startup", MagicMock())
    monkeypatch.setattr(
        cli,
        "run_experiment",
        MagicMock(return_value={
            "experiment_id": "experiment-123",
            "status": "completed",
        }),
    )
    monkeypatch.setattr(cli, "build_statistical_comparison", lambda _: {
        "status": "available",
        "comparisons": {
            "skill_vs_control": {
                "verdict": "inconclusive",
                "inference_status": "insufficient_tasks",
                "contributing_tasks": 1,
                "matched_pairs": 3,
            }
        },
    })

    monkeypatch.setattr(sys, "argv", [
        "tameshi", "check-skill",
        "--skill", "my-skill",
        "--control", "python-reference",
        "--task", "test-task",
        "--provider", "groq",
        "--model", "test-model",
        "--runs-dir", str(tmp_path / "runs"),
    ])

    assert cli.main() == 1
    assert "rate_limiter" not in adapter_class.call_args.kwargs

def test_check_skill_rate_limit_rpm_requires_rate_limit(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(sys, "argv", [
        "tameshi",
        "check-skill",
        "--skill", "my-skill",
        "--control", "python-reference",
        "--task", "hello_world",
        "--provider", "groq",
        "--model", "test-model",
        "--rate-limit-rpm", "5",
        "--runs-dir", str(tmp_path / "runs"),
    ])

    with pytest.raises(SystemExit) as exc:
        cli.main()

    assert exc.value.code == 2