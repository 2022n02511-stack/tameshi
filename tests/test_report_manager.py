
import json

from skilltest import report_manager


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def test_discover_analysis_reports(tmp_path, monkeypatch):
    monkeypatch.setattr(
        report_manager,
        "discover_archive",
        lambda runs_dir: {"runs": {}, "experiments": []},
    )

    write_json(
        tmp_path / "analysis" / "run-1" / "summary.json",
        {
            "run_id": "run-1",
            "status": "completed",
            "total_agents": 2,
            "completed": 2,
            "failed": 0,
            "generated_at": "2026-12-07T20:00:00+00:00",
        },
    )

    write_json(
        tmp_path / "analysis" / "run-2" / "summary.json",
        {
            "run_id": "run-2",
            "status": "partial",
            "total_agents": 2,
            "completed": 1,
            "failed": 1,
            "generated_at": "2026-12-07T21:00:00+00:00",
        },
    )

    reports = report_manager.discover_reports(tmp_path)

    assert len(reports) == 2
    assert reports[0]["id"] == "run-2"
    assert reports[0]["status"] == "partial"
    assert reports[1]["id"] == "run-1"
    assert reports[1]["status"] == "completed"


def test_discover_orchestration_report(tmp_path, monkeypatch):
    monkeypatch.setattr(
        report_manager,
        "discover_archive",
        lambda runs_dir: {"runs": {}, "experiments": []},
    )

    write_json(
        tmp_path / "orchestration" / "orch-1" / "report.json",
        {
            "report_type": "orchestration",
            "orchestration_id": "orch-1",
            "generated_at": "2026-12-07T20:00:00+00:00",
            "summary": {
                "failed": 1,
                "other": 0,
            },
        },
    )

    reports = report_manager.discover_reports(tmp_path)

    assert len(reports) == 1
    assert reports[0]["type"] == "orchestration"
    assert reports[0]["id"] == "orch-1"
    assert reports[0]["status"] == "failed"


def test_discover_ignores_exported_or_invalid_reports(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        report_manager,
        "discover_archive",
        lambda runs_dir: {"runs": {}, "experiments": []},
    )

    directory = tmp_path / "orchestration" / "orch-1"

    write_json(
        directory / "report.json",
        {
            "orchestration_id": "orch-1",
            "generated_at": "2026-12-07T20:00:00+00:00",
            "summary": {"failed": 0, "other": 0},
        },
    )

    write_json(directory / "report.export.json", {"ignored": True})

    invalid = tmp_path / "analysis" / "bad" / "summary.json"
    invalid.parent.mkdir(parents=True)
    invalid.write_text("{invalid json", encoding="utf-8")

    reports = report_manager.discover_reports(tmp_path)

    assert len(reports) == 1
    assert reports[0]["id"] == "orch-1"


def test_discover_empty_directory(tmp_path, monkeypatch):
    monkeypatch.setattr(
        report_manager,
        "discover_archive",
        lambda runs_dir: {"runs": {}, "experiments": []},
    )

    assert report_manager.discover_reports(tmp_path) == []


def test_discover_benchmark_runs_and_experiments(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        report_manager,
        "discover_archive",
        lambda runs_dir: {
            "runs": {
                "run-1": {
                    "started_at": "2026-12-07T20:00:00+00:00",
                    "provider": "groq",
                    "model": "test-model",
                    "task_id": "hello",
                    "end_to_end_success": True,
                    "_result_file": str(tmp_path / "run-1" / "result.json"),
                }
            },
            "experiments": [
                {
                    "id": "exp-1",
                    "started_at": "2026-12-07T21:00:00+00:00",
                    "provider": "groq",
                    "model": "test-model",
                    "task": "hello",
                    "status": "completed",
                }
            ],
        },
    )

    reports = report_manager.discover_reports(tmp_path)

    assert len(reports) == 2
    assert reports[0]["type"] == "benchmark_experiment"
    assert reports[1]["type"] == "benchmark_run"
    assert reports[1]["status"] == "completed"
    assert reports[1]["provider"] == "groq"

def sample_reports():
    return [
        {"id": "abcdef123456", "type": "analysis"},
        {"id": "123456abcdef", "type": "orchestration"},
        {"id": "fedcba654321", "type": "analysis"},
    ]


def test_resolve_report_by_full_id():
    reports = sample_reports()

    result = report_manager.resolve_report(
        reports, "abcdef123456"
    )

    assert result["id"] == "abcdef123456"


def test_resolve_report_by_short_id():
    reports = sample_reports()

    result = report_manager.resolve_report(reports, "abcdef")

    assert result["id"] == "abcdef123456"


def test_resolve_report_by_number():
    reports = sample_reports()

    result = report_manager.resolve_report(reports, "2")

    assert result["id"] == "123456abcdef"


def test_resolve_latest_report():
    reports = sample_reports()

    result = report_manager.resolve_report(reports, "latest")

    assert result["id"] == "abcdef123456"


def test_resolve_report_rejects_ambiguous_short_id():
    reports = sample_reports()
    reports.append({
        "id": "abcdef999999",
        "type": "orchestration",
    })

    import pytest

    with pytest.raises(ValueError, match="ambiguous"):
        report_manager.resolve_report(reports, "abcdef")


def test_resolve_report_rejects_unknown_id():
    import pytest

    with pytest.raises(ValueError, match="No report"):
        report_manager.resolve_report(
            sample_reports(), "unknown"
        )


def test_filter_reports_by_type_and_status():
    reports = [
        {"id": "1", "type": "analysis", "status": "completed"},
        {"id": "2", "type": "orchestration", "status": "failed"},
        {"id": "3", "type": "analysis", "status": "failed"},
    ]

    result = report_manager.filter_reports(
        reports,
        report_type="analysis",
        status="failed",
    )

    assert [report["id"] for report in result] == ["3"]


def test_filter_reports_by_provider_model_and_task():
    reports = [
        {
            "id": "1", "provider": "groq",
            "model": "model-a", "task": "hello",
        },
        {
            "id": "2", "provider": "gemini",
            "model": "model-b", "task": "calculator",
        },
    ]

    result = report_manager.filter_reports(
        reports,
        provider="groq",
        model="model-a",
        task="hello",
    )

    assert [report["id"] for report in result] == ["1"]


def test_filter_reports_without_filters_returns_all():
    reports = sample_reports()

    assert report_manager.filter_reports(reports) == reports


def test_resolve_report_rejects_invalid_position():
    import pytest

    with pytest.raises(ValueError, match="position"):
        report_manager.resolve_report(sample_reports(), "10")


def test_exact_numeric_id_takes_precedence_over_position():
    reports = [
        {"id": "123", "type": "analysis"},
        {"id": "456", "type": "orchestration"},
    ]

    result = report_manager.resolve_report(reports, "123")

    assert result["id"] == "123"


def test_select_multiple_reports():
    reports = sample_reports()

    result = report_manager.select_reports(
        reports, ["1", "3"]
    )

    assert [report["id"] for report in result] == [
        "abcdef123456",
        "fedcba654321",
    ]


def test_select_reports_deduplicates_preserving_order():
    reports = sample_reports()

    result = report_manager.select_reports(
        reports, ["2", "123456abcdef", "1"]
    )

    assert [report["id"] for report in result] == [
        "123456abcdef",
        "abcdef123456",
    ]


def test_select_reports_rejects_unknown_identifier():
    import pytest

    with pytest.raises(ValueError, match="No report"):
        report_manager.select_reports(
            sample_reports(), ["1", "unknown"]
        )


def test_select_reports_empty_selection():
    assert report_manager.select_reports(
        sample_reports(), []
    ) == []

def test_discover_orchestration_handles_invalid_summary(tmp_path, monkeypatch):
    monkeypatch.setattr(
        report_manager,
        "discover_archive",
        lambda runs_dir: {"runs": {}, "experiments": []},
    )

    for run_id, summary in [
        ("list-summary", []),
        ("none-summary", None),
        ("string-summary", "invalid"),
    ]:
        write_json(
            tmp_path / "orchestration" / run_id / "report.json",
            {
                "orchestration_id": run_id,
                "summary": summary,
            },
        )

    reports = report_manager.discover_reports(tmp_path)

    assert len(reports) == 3
    assert all(report["status"] == "failed" for report in reports)

def test_discover_reports_handles_out_of_range_numeric_timestamp(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        report_manager,
        "discover_archive",
        lambda runs_dir: {"runs": {}, "experiments": []},
    )

    write_json(
        tmp_path / "analysis" / "run-1" / "summary.json",
        {
            "run_id": "run-1",
            "status": "completed",
            "generated_at": 1e100,
        },
    )

    reports = report_manager.discover_reports(tmp_path)

    assert len(reports) == 1
    assert reports[0]["id"] == "run-1"

def test_discover_suite_experiment(tmp_path, monkeypatch):
    monkeypatch.setattr(
        report_manager,
        "discover_archive",
        lambda runs_dir: {
            "runs": {},
            "experiments": [
                {
                    "id": "suite-exp-1",
                    "started_at": "2026-12-22T10:00:00+00:00",
                    "provider": "groq",
                    "model": "test-model",
                    "experiment_type": "suite",
                    "tasks": [
                        {"task_id": "hello_world", "sha256": "abc"},
                        {"task_id": "buggy_calculator", "sha256": "def"},
                        {"task_id": "transaction_processor", "sha256": "ghi"},
                    ],
                    "status": "completed",
                }
            ],
        },
    )

    reports = report_manager.discover_reports(tmp_path)

    assert len(reports) == 1

    report = reports[0]
    assert report["type"] == "benchmark_experiment"
    assert report["id"] == "suite-exp-1"
    assert report["experiment_type"] == "suite"
    assert report["task_count"] == 3
    assert report["task"] == "Suite (3 tasks)"
    assert report["status"] == "completed"