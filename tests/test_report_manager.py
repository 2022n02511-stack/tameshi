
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
