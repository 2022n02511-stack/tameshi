import json
import pytest
from pathlib import Path
import csv
import skilltest.export_report as exporter
from rich.console import Console

from skilltest.archive_report import (
    build_kpi_cards,
    build_success_table,
    build_observation_validity_table,
    build_grouped_observation_table,
    build_condition_summary,
)


def test_read_text_artifact_handles_missing_and_available(tmp_path):
    missing = exporter.read_text_artifact(tmp_path / "missing.txt")
    assert missing == {"status": "missing", "content": None}

    path = tmp_path / "prompt.txt"
    path.write_text("hello", encoding="utf-8")

    available = exporter.read_text_artifact(path)
    assert available == {"status": "available", "content": "hello"}


def test_read_text_artifact_handles_unreadable(tmp_path, monkeypatch):
    path = tmp_path / "prompt.txt"
    path.write_text("hello", encoding="utf-8")

    def fail_read(*args, **kwargs):
        raise OSError("read failed")

    monkeypatch.setattr(Path, "read_text", fail_read)

    result = exporter.read_text_artifact(path)
    assert result == {"status": "unreadable", "content": None}


def test_safe_relative_path_rejects_external_path(tmp_path):
    root = tmp_path / "runs"
    root.mkdir()

    inside = root / "result.json"
    inside.touch()

    outside = tmp_path / "outside.json"
    outside.touch()

    assert exporter.safe_relative_path(inside, root) == "result.json"
    assert exporter.safe_relative_path(outside, root) is None


def test_workspace_inventory_lists_files(tmp_path):
    root = tmp_path / "runs"
    workspace = root / "workspace"
    workspace.mkdir(parents=True)
    (workspace / "main.py").write_text("print('hello')", encoding="utf-8")

    result = exporter.workspace_inventory(workspace, root)

    assert result == {
        "status": "available",
        "path": "workspace",
        "files": ["main.py"],
    }


def test_workspace_inventory_rejects_external_path(tmp_path):
    root = tmp_path / "runs"
    root.mkdir()

    outside = tmp_path / "outside-workspace"
    outside.mkdir()
    (outside / "secret.txt").write_text("secret", encoding="utf-8")

    result = exporter.workspace_inventory(outside, root)

    assert result == {
        "status": "outside_archive",
        "path": None,
        "files": [],
    }


def test_build_run_export_preserves_incomplete_artifacts(tmp_path):
    root = tmp_path / "runs"
    run_dir = root / "run-1"
    run_dir.mkdir(parents=True)

    result_file = run_dir / "result.json"
    result_file.write_text("{}", encoding="utf-8")

    result = exporter.build_run_export(
        {
            "run_id": "run-1",
            "_result_file": str(result_file),
        },
        root,
    )

    assert result["record"]["_result_file"] == "run-1/result.json"
    assert result["artifacts"]["result"]["status"] == "available"
    assert result["artifacts"]["prompt"]["status"] == "missing"
    assert result["artifacts"]["agent_response"]["status"] == "missing"
    assert result["artifacts"]["workspace"]["status"] == "missing"


def test_build_run_export_reads_available_artifacts(tmp_path):
    root = tmp_path / "runs"
    run_dir = root / "run-1"
    workspace = run_dir / "workspace"
    workspace.mkdir(parents=True)

    result_file = run_dir / "result.json"
    result_file.write_text("{}", encoding="utf-8")
    (run_dir / "prompt.txt").write_text("Do the task", encoding="utf-8")
    (workspace / "main.py").write_text("print('ok')", encoding="utf-8")

    result = exporter.build_run_export(
        {
            "run_id": "run-1",
            "_result_file": str(result_file),
            "workspace": str(workspace),
            "agent_result": {"response": "Completed"},
        },
        root,
    )

    artifacts = result["artifacts"]

    assert artifacts["prompt"]["content"] == "Do the task"
    assert artifacts["agent_response"]["content"] == "Completed"
    assert artifacts["workspace"]["files"] == ["main.py"]
    assert result["record"]["workspace"] == "run-1/workspace"


def test_build_run_export_does_not_read_external_prompt(tmp_path):
    root = tmp_path / "runs"
    root.mkdir()

    outside = tmp_path / "outside"
    outside.mkdir()

    result_file = outside / "result.json"
    result_file.write_text("{}", encoding="utf-8")
    (outside / "prompt.txt").write_text("external prompt", encoding="utf-8")

    result = exporter.build_run_export(
        {"_result_file": str(result_file)},
        root,
    )

    assert result["artifacts"]["result"]["status"] == "unknown"
    assert result["artifacts"]["prompt"]["status"] == "missing"
    assert result["artifacts"]["prompt"]["content"] is None


def test_load_experiment_artifacts_handles_missing_files(tmp_path):
    result = exporter.load_experiment_artifacts(tmp_path, "experiment-1")

    assert result["experiment"]["status"] == "missing"
    assert result["manifest"]["status"] == "missing"


def test_load_experiment_artifacts_reads_json(tmp_path):
    experiment_dir = tmp_path / "experiments" / "experiment-1"
    experiment_dir.mkdir(parents=True)

    metadata = {"experiment_id": "experiment-1"}
    (experiment_dir / "experiment.json").write_text(
        json.dumps(metadata),
        encoding="utf-8",
    )

    result = exporter.load_experiment_artifacts(tmp_path, "experiment-1")

    assert result["experiment"] == {
        "status": "available",
        "data": metadata,
    }
    assert result["manifest"]["status"] == "missing"


def test_build_archive_export_preserves_incomplete_archive(tmp_path, monkeypatch):
    monkeypatch.setattr(
        exporter,
        "discover_archive",
        lambda **kwargs: {
            "runs": {
                "run-1": {
                    "run_id": "run-1",
                    "_result_file": None,
                }
            },
            "experiments": [],
            "inventory": {},
            "issues": {},
        },
    )
    monkeypatch.setattr(
        exporter,
        "calculate_summary",
        lambda runs: {"total_runs": len(runs)},
    )

    result = exporter.build_archive_export(tmp_path)

    assert result["schema_version"] == 1
    assert result["summary"] == {"total_runs": 1}
    assert len(result["runs"]) == 1
    assert result["runs"][0]["artifacts"]["result"]["status"] == "unknown"


def test_export_json_report_writes_file(tmp_path, monkeypatch):
    monkeypatch.setattr(
        exporter,
        "build_archive_export",
        lambda **kwargs: {"schema_version": 1, "runs": []},
    )

    output = exporter.export_json_report(tmp_path)

    assert output == (
        tmp_path / "reports" / "archive" / "archive-report.json"
    )
    assert json.loads(output.read_text(encoding="utf-8")) == {
        "schema_version": 1,
        "runs": [],
    }


def test_html_report_contains_interactive_controls():
    document = exporter._html_report_document({
        "generated_at": "2026-12-05",
        "summary": {},
        "experiments": [],
        "runs": [],
        "inventory": {},
        "issues": {},
    })

    assert "<!DOCTYPE html>" in document
    assert 'id: "search"' in document            # built by the page script now
    assert '"all providers"' in document         # selects are found by label,
    assert '"all conditions"' in document        # not by id
    assert 'id="theme"' in document              # still static, from the theme
    assert 'id="download"' in document
    assert "renderRuns" in document
    assert "__DATA__" not in document


def test_html_report_escapes_script_injection():
    document = exporter._html_report_document({
        "generated_at": "test",
        "summary": {},
        "experiments": [],
        "runs": [{
            "record": {"run_id": "</script><script>alert(1)</script>"},
            "artifacts": {},
        }],
        "inventory": {},
        "issues": {},
    })

    assert "</script><script>alert(1)</script>" not in document
    assert "\\u003c/script\\u003e" in document


def test_export_html_report_writes_file(tmp_path, monkeypatch):
    monkeypatch.setattr(
        exporter,
        "build_archive_export",
        lambda **kwargs: {
            "generated_at": "test",
            "summary": {},
            "experiments": [],
            "runs": [],
            "inventory": {},
            "issues": {},
        },
    )

    output = exporter.export_html_report(tmp_path)

    assert output.is_file()
    assert output.name == "archive-report.html"
    assert "<!DOCTYPE html>" in output.read_text(encoding="utf-8")


def test_build_text_report_includes_archive_details():
    report = exporter.build_text_report({
        "generated_at": "test",
        "summary": {"total_runs": 2},
        "experiments": [{
            "summary": {
                "id": "exp-1",
                "task": "hello",
                "provider": "groq",
                "model": "test-model",
                "run_count": 2,
                "status": "completed",
            }
        }],
        "runs": [{
            "record": {
                "run_id": "run-1",
                "provider": "groq",
                "model": "test-model",
                "condition": "skill",
                "end_to_end_success": True,
            },
            "artifacts": {
                "prompt": {"status": "missing"},
            },
        }],
        "issues": {},
    })

    assert "Total Runs: 2" in report
    assert "exp-1" in report
    assert "run-1" in report
    assert "prompt: missing" in report

def test_build_text_report_handles_malformed_data():
    report = exporter.build_text_report({
        "generated_at": "test",
        "summary": [],
        "experiments": [
            None,
            {"summary": []},
        ],
        "runs": [
            None,
            {
                "record": [],
                "artifacts": {
                    "prompt": None,
                    "response": "invalid",
                },
            },
        ],
        "issues": {},
    })

    assert "Experiments: 2" in report
    assert "Runs: 2" in report
    assert "Unknown" in report

def test_export_txt_report_writes_file(tmp_path, monkeypatch):
    monkeypatch.setattr(
        exporter,
        "build_archive_export",
        lambda **kwargs: {
            "generated_at": "test",
            "summary": {"total_runs": 0},
            "experiments": [],
            "runs": [],
            "issues": {},
        },
    )

    output = exporter.export_txt_report(tmp_path)

    assert output.is_file()
    assert output.name == "archive-report.txt"
    assert "SKILLTEST ARCHIVE REPORT" in output.read_text(
        encoding="utf-8"
    )

def test_individual_text_report_includes_statistical_comparison():
    data = {
        "report_type": "benchmark_experiment",
        "summary": {"id": "experiment-1"},
        "runs": [],
        "statistical_comparison": {
            "status": "available",
            "method": "hierarchical_paired_bootstrap",
            "confidence_level": 0.95,
            "comparisons": {
                "skill_vs_control": {
                    "priority": "primary",
                    "comparator": "control",
                    "effect_pp": 15.0,
                    "ci_lower_pp": 5.0,
                    "ci_upper_pp": 25.0,
                    "verdict": "helped",
                    "inference_status": "available",
                    "contributing_tasks": 12,
                    "matched_pairs": 96,
                    "scheduled_pairs": 96,
                    "excluded_pairs": 0,
                    "pair_coverage": 1.0,
                    "exclusions_by_reason": {},
                    "per_task": [],
                },
            },
        },
    }

    content = exporter.build_individual_text_report(data)

    assert "STATISTICAL COMPARISON" in content
    assert "Skill Vs Control" in content
    assert "Effect: 15.0 pp" in content
    assert "95% CI: [5.0, 25.0]" in content
    assert "Verdict: helped" in content
    assert "Matched pairs: 96" in content

def test_individual_html_includes_statistical_comparison(
    tmp_path,
    monkeypatch,
):
    data = {
        "report_type": "benchmark_experiment",
        "generated_at": "2026-12-22T00:00:00+00:00",
        "summary": {"id": "experiment-1"},
        "runs": [],
        "statistical_comparison": {
            "status": "available",
            "method": "hierarchical_paired_bootstrap",
            "confidence_level": 0.95,
            "bootstrap_resamples": 10000,
            "comparisons": {
                "skill_vs_control": {
                    "priority": "primary",
                    "comparator": "control",
                    "effect_pp": 15.0,
                    "ci_lower_pp": 5.0,
                    "ci_upper_pp": 25.0,
                    "verdict": "helped",
                    "inference_status": "available",
                    "contributing_tasks": 12,
                    "matched_pairs": 96,
                    "scheduled_pairs": 96,
                    "excluded_pairs": 0,
                    "pair_coverage": 1.0,
                    "exclusions_by_reason": {},
                    "per_task": [],
                },
            },
        },
    }

    monkeypatch.setattr(
        exporter,
        "build_experiment_report_export",
        lambda *_: data,
    )

    output = exporter.export_individual_html_report(
        tmp_path,
        "experiment-1",
        "benchmark_experiment",
    )

    content = output.read_text(encoding="utf-8")

    assert "Statistical comparison" in content
    assert "skill_vs_control" in content
    assert '"effect_pp": 15.0' in content
    assert '"verdict": "helped"' in content
    assert '"method": "hierarchical_paired_bootstrap"' in content

    # Verify the client-side renderer formats the comparison.
    assert 'name.replace(/_/g, " ").toUpperCase()' in content
    assert '`${display(r.effect_pp)} pp`' in content

def test_build_run_export_resolves_symlinked_result_directory(tmp_path):
    root = tmp_path / "runs"
    actual_dir = root / "actual"
    alias_dir = root / "alias"

    actual_dir.mkdir(parents=True)
    alias_dir.mkdir()

    result_file = actual_dir / "result.json"
    result_file.write_text("{}", encoding="utf-8")
    (actual_dir / "prompt.txt").write_text(
        "actual prompt",
        encoding="utf-8",
    )

    linked_result = alias_dir / "result.json"
    linked_result.symlink_to(result_file)

    result = exporter.build_run_export(
        {"_result_file": str(linked_result)},
        root,
    )

    assert result["artifacts"]["prompt"]["status"] == "available"
    assert result["artifacts"]["prompt"]["content"] == "actual prompt"

def test_load_experiment_artifacts_rejects_external_experiment_path(
    tmp_path,
):
    root = tmp_path / "runs"
    experiments = root / "experiments"
    experiments.mkdir(parents=True)

    outside = root / "outside"
    outside.mkdir()

    (outside / "experiment.json").write_text(
        '{"secret": true}',
        encoding="utf-8",
    )

    result = exporter.load_experiment_artifacts(
        root,
        "../outside",
    )

    assert result["experiment"] == {
        "status": "unreadable",
        "data": None,
    }
    assert result["manifest"] == {
        "status": "unreadable",
        "data": None,
    }    


def test_export_csv_report_writes_run_data(tmp_path, monkeypatch):
    monkeypatch.setattr(
        exporter,
        "build_archive_export",
        lambda **kwargs: {
            "runs": [{
                "record": {
                    "run_id": "run-1",
                    "task_id": "hello_world",
                    "provider": "groq",
                    "model": "test-model",
                    "condition": "baseline",
                    "agent_success": True,
                    "evaluation_passed": True,
                    "end_to_end_success": True,
                    "_input_tokens": 100,
                    "_output_tokens": 50,
                    "_total_tokens": 150,
                    "failure_category": None,
                    "agent_result": {
                        "duration_seconds": 2.5,
                    },
                }
            }]
        },
    )

    output = exporter.export_csv_report(tmp_path)

    assert output.is_file()
    assert output.name == "archive-runs.csv"

    import csv

    with output.open(newline="", encoding="utf-8") as csv_file:
        rows = list(csv.DictReader(csv_file))

    assert len(rows) == 1
    assert rows[0]["run_id"] == "run-1"
    assert rows[0]["task_id"] == "hello_world"
    assert rows[0]["provider"] == "groq"
    assert rows[0]["total_tokens"] == "150"
    assert rows[0]["duration_seconds"] == "2.5"
    assert rows[0]["end_to_end_success"] == "True"


def test_export_csv_report_handles_missing_values(tmp_path, monkeypatch):
    monkeypatch.setattr(
        exporter,
        "build_archive_export",
        lambda **kwargs: {
            "runs": [{
                "record": {
                    "run_id": "run-2",
                    "agent_result": {},
                }
            }]
        },
    )

    output = exporter.export_csv_report(tmp_path)

    import csv

    with output.open(newline="", encoding="utf-8") as csv_file:
        rows = list(csv.DictReader(csv_file))

    assert len(rows) == 1
    assert rows[0]["run_id"] == "run-2"
    assert rows[0]["provider"] == ""
    assert rows[0]["total_tokens"] == ""
    assert rows[0]["duration_seconds"] == ""

def test_export_csv_report_handles_malformed_data(tmp_path, monkeypatch):
    monkeypatch.setattr(
        exporter,
        "build_archive_export",
        lambda **kwargs: {
            "runs": [
                None,
                {"record": []},
                {
                    "record": {
                        "run_id": "run-3",
                        "agent_result": "invalid",
                    },
                },
            ],
        },
    )

    output = exporter.export_csv_report(tmp_path)

    import csv

    with output.open(newline="", encoding="utf-8") as csv_file:
        rows = list(csv.DictReader(csv_file))

    assert len(rows) == 3
    assert rows[0]["run_id"] == ""
    assert rows[1]["run_id"] == ""
    assert rows[2]["run_id"] == "run-3"
    assert rows[2]["duration_seconds"] == ""

def test_build_run_report_export(tmp_path, monkeypatch):
    record = {
        "run_id": "run-1",
        "_result_file": None,
        "agent_result": {"response": "Completed"},
    }

    monkeypatch.setattr(
        exporter,
        "discover_archive",
        lambda *args, **kwargs: {
            "runs": {"run-1": record},
            "experiments": [],
        },
    )

    result = exporter.build_run_report_export(tmp_path, "run-1")

    assert result["report_type"] == "benchmark_run"
    assert result["run"]["record"]["run_id"] == "run-1"
    assert result["run"]["artifacts"]["agent_response"]["content"] == "Completed"

def test_export_individual_csv_report_includes_statistical_comparisons(
    tmp_path,
    monkeypatch,
):
    data = {
        "runs": [],
        "statistical_comparison": {
            "status": "available",
            "method": "hierarchical_paired_bootstrap",
            "confidence_level": 0.95,
            "comparisons": {
                "skill_vs_control": {
                    "priority": "primary",
                    "comparator": "control",
                    "effect_pp": 15.0,
                    "ci_lower_pp": 5.0,
                    "ci_upper_pp": 25.0,
                    "verdict": "helped",
                    "inference_status": "available",
                    "contributing_tasks": 12,
                    "matched_pairs": 96,
                    "scheduled_pairs": 96,
                    "excluded_pairs": 0,
                    "pair_coverage": 1.0,
                    "condition_coverage": {},
                    "exclusions_by_reason": {},
                },
            },
        },
    }

    monkeypatch.setattr(
        exporter,
        "build_experiment_report_export",
        lambda *_: data,
    )

    output = exporter.export_individual_csv_report(
        tmp_path,
        "experiment-1",
        "benchmark_experiment",
    )

    with output.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))

    assert len(rows) == 1
    assert rows[0]["record_type"] == "statistical_comparison"
    assert rows[0]["comparison_name"] == "skill_vs_control"
    assert rows[0]["effect_pp"] == "15.0"
    assert rows[0]["ci_lower_pp"] == "5.0"
    assert rows[0]["ci_upper_pp"] == "25.0"
    assert rows[0]["verdict"] == "helped"
    assert rows[0]["matched_pairs"] == "96"

def test_build_run_report_export_rejects_unknown_id(tmp_path, monkeypatch):
    monkeypatch.setattr(
        exporter,
        "discover_archive",
        lambda *args, **kwargs: {"runs": {}, "experiments": []},
    )

    import pytest

    with pytest.raises(ValueError, match="Benchmark run not found"):
        exporter.build_run_report_export(tmp_path, "missing")


def test_build_experiment_report_export(tmp_path, monkeypatch):
    experiment_dir = tmp_path / "experiments" / "experiment-1"
    experiment_dir.mkdir(parents=True)

    metadata = {"experiment_id": "experiment-1"}
    manifest = {"status": "completed"}

    (experiment_dir / "experiment.json").write_text(
        json.dumps(metadata),
        encoding="utf-8",
    )
    (experiment_dir / "experiment_manifest.json").write_text(
        json.dumps(manifest),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        exporter,
        "discover_archive",
        lambda *args, **kwargs: {
            "runs": {
                "run-1": {
                    "run_id": "run-1",
                    "_experiment_id": "experiment-1",
                    "_result_file": None,
                },
            },
            "experiments": [
                {"id": "experiment-1", "run_count": 1},
            ],
        },
    )

    result = exporter.build_experiment_report_export(
        tmp_path,
        "experiment-1",
    )

    assert result["report_type"] == "benchmark_experiment"
    assert result["summary"]["id"] == "experiment-1"
    assert result["artifacts"]["experiment"]["data"] == metadata
    assert result["artifacts"]["manifest"]["data"] == manifest
    assert len(result["runs"]) == 1
    assert result["runs"][0]["record"]["run_id"] == "run-1"
    assert result["statistical_comparison"]["status"] == "unavailable"
    assert result["statistical_comparison"]["method"] == (
        "hierarchical_paired_bootstrap"
    )
    assert result["statistical_comparison"]["comparisons"] == {}


def test_build_experiment_report_export_rejects_unknown_id(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        exporter,
        "discover_archive",
        lambda *args, **kwargs: {
            "runs": {},
            "experiments": [],
        },
    )

    import pytest

    with pytest.raises(ValueError, match="Benchmark experiment not found"):
        exporter.build_experiment_report_export(tmp_path, "missing")

def test_build_archive_export_includes_experiment_artifacts(
    tmp_path,
    monkeypatch,
):
    experiments = [
        {"id": "exp-1", "task": "hello_world", "run_count": 1,
         "status": "completed"},
        {"id": "exp-2", "task": "buggy_calculator", "run_count": 1,
         "status": "completed"},
    ]

    monkeypatch.setattr(
        exporter,
        "discover_archive",
        lambda **kwargs: {
            "runs": {},
            "experiments": experiments,
            "inventory": {},
            "issues": {},
        },
    )
    monkeypatch.setattr(
        exporter,
        "calculate_summary",
        lambda runs: {"total_runs": len(runs)},
    )

    def load_artifacts(root, experiment_id):
        if experiment_id == "exp-1":
            return {
                "experiment": {
                    "status": "available",
                    "data": {"id": "exp-1"},
                },
                "manifest": {"status": "missing", "data": None},
            }
        return {
            "experiment": {"status": "missing", "data": None},
            "manifest": {"status": "missing", "data": None},
        }

    monkeypatch.setattr(
        exporter, "load_experiment_artifacts", load_artifacts
    )

    monkeypatch.setattr(
        exporter,
        "build_statistical_comparison",
        lambda data: {
            "status": "available",
            "experiment_id": data["id"],
        },
    )

    result = exporter.build_archive_export(tmp_path)

    assert len(result["experiments"]) == 2

    first, second = result["experiments"]

    assert first["statistical_comparison"] == {
        "status": "available",
        "experiment_id": "exp-1",
    }
    assert second["statistical_comparison"]["status"] == "unavailable"
    assert second["statistical_comparison"]["comparisons"] == {}

def test_export_individual_json_report_writes_file(tmp_path, monkeypatch):
    monkeypatch.setattr(
        exporter,
        "build_run_report_export",
        lambda *args, **kwargs: {
            "report_type": "benchmark_run",
            "run": {"record": {"run_id": "run-1"}},
        },
    )

    output = exporter.export_individual_json_report(
        tmp_path,
        "run-1",
        "benchmark_run",
    )

    assert output == tmp_path / "reports" / "runs" / "run-1.json"
    data = json.loads(output.read_text(encoding="utf-8"))
    assert data["run"]["record"]["run_id"] == "run-1"

def test_export_individual_csv_report_writes_file(tmp_path, monkeypatch):
    monkeypatch.setattr(
        exporter,
        "build_run_report_export",
        lambda *args, **kwargs: {
            "run": {
                "record": {
                    "run_id": "run-1",
                    "task_id": "hello_world",
                    "provider": "groq",
                    "model": "test-model",
                    "condition": "baseline",
                    "agent_success": True,
                    "evaluation_passed": True,
                    "end_to_end_success": True,
                    "_input_tokens": 10,
                    "_output_tokens": 20,
                    "_total_tokens": 30,
                    "agent_result": {"duration_seconds": 1.5},
                    "failure_category": None,
                }
            }
        },
    )

    output = exporter.export_individual_csv_report(
        tmp_path,
        "run-1",
        "benchmark_run",
    )

    assert output == tmp_path / "reports" / "runs" / "run-1.csv"

    with output.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))

    assert len(rows) == 1
    assert rows[0]["run_id"] == "run-1"
    assert rows[0]["end_to_end_success"] == "True"
    assert rows[0]["total_tokens"] == "30"


def test_export_individual_experiment_csv_report_writes_file(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        exporter,
        "build_experiment_report_export",
        lambda *args, **kwargs: {
            "runs": [
                {
                    "record": {
                        "run_id": "run-1",
                        "task_id": "hello_world",
                        "provider": "groq",
                        "model": "test-model",
                        "condition": "baseline",
                        "agent_success": True,
                        "evaluation_passed": True,
                        "end_to_end_success": True,
                        "_input_tokens": 10,
                        "_output_tokens": 20,
                        "_total_tokens": 30,
                        "agent_result": {"duration_seconds": 1.5},
                    }
                },
                {
                    "record": {
                        "run_id": "run-2",
                        "task_id": "hello_world",
                        "provider": "groq",
                        "model": "test-model",
                        "condition": "skill",
                        "agent_success": True,
                        "evaluation_passed": False,
                        "end_to_end_success": False,
                        "_input_tokens": 15,
                        "_output_tokens": 25,
                        "_total_tokens": 40,
                        "agent_result": {"duration_seconds": 2.0},
                    }
                },
            ]
        },
    )

    output = exporter.export_individual_csv_report(
        tmp_path,
        "experiment-1",
        "benchmark_experiment",
    )

    assert output == (
        tmp_path / "reports" / "experiments" / "experiment-1.csv"
    )

    with output.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))

    assert len(rows) == 3
    assert rows[0]["record_type"] == "run"
    assert rows[1]["record_type"] == "run"
    assert rows[0]["run_id"] == "run-1"
    assert rows[1]["run_id"] == "run-2"
    assert rows[1]["end_to_end_success"] == "False"
    assert rows[1]["total_tokens"] == "40"
    assert rows[2]["record_type"] == "statistical_comparison"
    assert rows[2]["comparison_status"] == "unavailable"

def test_export_individual_csv_report_rejects_unsupported_type(tmp_path):
    with pytest.raises(
        ValueError,
        match="Unsupported individual report type",
    ):
        exporter.export_individual_csv_report(
            tmp_path,
            "report-1",
            "archive",
 
        )


def test_archive_csv_includes_runs_and_multiple_experiment_comparisons(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        exporter,
        "build_archive_export",
        lambda **kwargs: {
            "runs": [
                {
                    "record": {
                        "run_id": "run-1",
                        "task_id": "task-a",
                        "end_to_end_success": True,
                        "_total_tokens": 100,
                    },
                },
                {
                    "record": {
                        "run_id": "run-2",
                        "task_id": "task-b",
                        "end_to_end_success": False,
                        "_total_tokens": 40,
                    },
                },
            ],
            "experiments": [
                {
                    "summary": {"id": "exp-1"},
                    "statistical_comparison": {
                        "status": "available",
                        "method": "hierarchical_paired_bootstrap",
                        "confidence_level": 0.95,
                        "comparisons": {
                            "skill_vs_control": {
                                "priority": "primary",
                                "comparator": "control",
                                "effect_pp": 15.0,
                                "ci_lower_pp": 5.0,
                                "ci_upper_pp": 25.0,
                                "verdict": "helped",
                                "matched_pairs": 96,
                            },
                        },
                    },
                },
                {
                    "summary": {"id": "exp-2"},
                    "statistical_comparison": {
                        "status": "unavailable",
                        "method": "hierarchical_paired_bootstrap",
                        "confidence_level": 0.95,
                        "unavailable_reason": "Original artifact is missing.",
                        "comparisons": {},
                    },
                },
            ],
        },
    )

    output = exporter.export_csv_report(tmp_path)

    with output.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))

    assert len(rows) == 4

    # Existing run rows are preserved.
    run_rows = [r for r in rows if r["record_type"] == "run"]
    assert len(run_rows) == 2
    assert run_rows[0]["run_id"] == "run-1"
    assert run_rows[0]["total_tokens"] == "100"
    assert run_rows[1]["run_id"] == "run-2"
    assert run_rows[1]["end_to_end_success"] == "False"
    assert run_rows[1]["total_tokens"] == "40"

    # Available comparisons remain associated with their experiment.
    available_rows = [
        r for r in rows
        if r["record_type"] == "statistical_comparison"
        and r["comparison_status"] == "available"
    ]
    assert len(available_rows) == 1
    assert available_rows[0]["experiment_id"] == "exp-1"
    assert available_rows[0]["comparison_name"] == "skill_vs_control"
    assert available_rows[0]["effect_pp"] == "15.0"
    assert available_rows[0]["verdict"] == "helped"

    # Unavailable comparisons are represented independently.
    unavailable_rows = [
        r for r in rows
        if r["record_type"] == "statistical_comparison"
        and r["comparison_status"] == "unavailable"
    ]
    assert len(unavailable_rows) == 1
    assert unavailable_rows[0]["experiment_id"] == "exp-2"
    assert unavailable_rows[0]["unavailable_reason"] == (
        "Original artifact is missing."
    )


def test_export_individual_txt_report_writes_run_report(
    tmp_path,
    monkeypatch,
):
    data = {
    "report_type": "benchmark_run",
    "generated_at": "2026-12-15T00:00:00+00:00",
    "run": {
        "record": {
            "run_id": "run-1",
            "task_id": "hello_world",
            "provider": "groq",
            "model": "test-model",
            "agent_success": True,
            "evaluation_passed": True,
            "end_to_end_success": True,
            "_total_tokens": 150,
        },
        "artifacts": {
            "agent_response": {
                "status": "available",
                "content": "Task completed successfully.",
            },
        },
    },
}

    monkeypatch.setattr(
        exporter,
        "build_run_report_export",
        lambda *_: data,
    )

    output = exporter.export_individual_txt_report(
        tmp_path,
        "run-1",
        "benchmark_run",
    )

    assert output == (
        tmp_path / "reports" / "runs" / "run-1.txt"
    )

    content = output.read_text(encoding="utf-8")

    assert "run-1" in content
    assert "hello_world" in content
    assert "groq" in content
    assert "150" in content
    assert "Task completed successfully." in content


def test_export_individual_txt_report_writes_experiment_report(
    tmp_path,
    monkeypatch,
):
    data = {
        "summary": {
            "id": "experiment-1",
            "task_id": "hello_world",
            "provider": "groq",
            "model": "test-model",
        },
        "artifacts": {
            "experiment": {
                "status": "available",
                "data": {"name": "Test experiment"},
            },
        },
        "runs": [
            {
                "record": {
                    "run_id": "run-1",
                    "end_to_end_success": True,
                },
                "artifacts": {},
            },
            {
                "record": {
                    "run_id": "run-2",
                    "end_to_end_success": False,
                },
                "artifacts": {},
            },
        ],
    }

    monkeypatch.setattr(
        exporter,
        "build_experiment_report_export",
        lambda *_: data,
    )

    output = exporter.export_individual_txt_report(
        tmp_path,
        "experiment-1",
        "benchmark_experiment",
    )

    assert output == (
        tmp_path
        / "reports"
        / "experiments"
        / "experiment-1.txt"
    )

    content = output.read_text(encoding="utf-8")

    assert "experiment-1" in content
    assert "run-1" in content
    assert "run-2" in content


def test_export_individual_txt_report_rejects_unsupported_type(
    tmp_path,
):
    with pytest.raises(
        ValueError,
        match="Unsupported individual report type",
    ):
        exporter.export_individual_txt_report(
            tmp_path,
            "report-1",
            "archive",
 
        )


def test_build_text_report_includes_archive_statistical_comparisons():
    report = exporter.build_text_report({
        "generated_at": "test",
        "summary": {"total_runs": 1},
        "experiments": [
            {
                "summary": {"id": "exp-1", "task": "hello"},
                "statistical_comparison": {
                    "status": "available",
                    "method": "hierarchical_paired_bootstrap",
                    "confidence_level": 0.95,
                    "comparisons": {
                        "skill_vs_control": {
                            "effect_pp": 15.0,
                            "ci_lower_pp": 5.0,
                            "ci_upper_pp": 25.0,
                            "verdict": "helped",
                            "matched_pairs": 96,
                        },
                    },
                },
            },
            {
                "summary": {"id": "exp-2", "task": "calculator"},
                "statistical_comparison": {
                    "status": "unavailable",
                    "method": "hierarchical_paired_bootstrap",
                    "unavailable_reason": "Original artifact is missing.",
                    "comparisons": {},
                },
            },
        ],
        "runs": [],
        "issues": {},
    })

    assert "exp-1" in report
    assert "exp-2" in report
    assert "STATISTICAL COMPARISON" in report
    assert "Skill Vs Control" in report
    assert "Effect: 15.0 pp" in report
    assert "95% CI: [5.0, 25.0]" in report
    assert "Verdict: helped" in report
    assert "Original artifact is missing." in report


def test_export_individual_html_report_writes_run_report(
    tmp_path,
    monkeypatch,
):
    data = {
        "report_type": "benchmark_run",
        "generated_at": "2026-12-15T00:00:00+00:00",
        "run": {
            "record": {
                "run_id": "run-1",
                "task_id": "hello_world",
                "provider": "groq",
                "model": "test-model",
                "end_to_end_success": True,
            },
            "artifacts": {
                "agent_response": {
                    "status": "available",
                    "content": "Task completed successfully.",
                },
            },
        },
    }

    monkeypatch.setattr(
        exporter,
        "build_run_report_export",
        lambda *_: data,
    )

    output = exporter.export_individual_html_report(
        tmp_path,
        "run-1",
        "benchmark_run",
    )

    assert output == (
        tmp_path / "reports" / "runs" / "run-1.html"
    )

    content = output.read_text(encoding="utf-8")

    assert "<!DOCTYPE html>" in content
    assert "run-1" in content
    assert "hello_world" in content
    assert "Task completed successfully." in content


def test_export_individual_html_report_writes_experiment_report(
    tmp_path,
    monkeypatch,
):
    data = {
        "report_type": "benchmark_experiment",
        "generated_at": "2026-12-15T00:00:00+00:00",
        "summary": {
            "id": "experiment-1",
            "task_id": "hello_world",
        },
        "artifacts": {},
        "runs": [
            {
                "record": {"run_id": "run-1"},
                "artifacts": {},
            },
            {
                "record": {"run_id": "run-2"},
                "artifacts": {},
            },
        ],
    }

    monkeypatch.setattr(
        exporter,
        "build_experiment_report_export",
        lambda *_: data,
    )

    output = exporter.export_individual_html_report(
        tmp_path,
        "experiment-1",
        "benchmark_experiment",
    )

    assert output == (
        tmp_path
        / "reports"
        / "experiments"
        / "experiment-1.html"
    )

    content = output.read_text(encoding="utf-8")

    assert "experiment-1" in content
    assert "run-1" in content
    assert "run-2" in content


def test_export_individual_html_report_escapes_untrusted_content(
    tmp_path,
    monkeypatch,
):
    data = {
        "report_type": "benchmark_run",
        "generated_at": "2026-12-15T00:00:00+00:00",
        "run": {
            "record": {
                "run_id": "run-1",
                "model": "<script>alert('x')</script>",
            },
            "artifacts": {},
        },
    }

    monkeypatch.setattr(
        exporter,
        "build_run_report_export",
        lambda *_: data,
    )

    output = exporter.export_individual_html_report(
        tmp_path,
        "run-1",
        "benchmark_run",
    )

    content = output.read_text(encoding="utf-8")

    assert "<script>alert('x')</script>" not in content
    assert "\\u003cscript\\u003e" in content


def test_export_individual_json_report_rejects_unsupported_type(tmp_path):
    import pytest

    with pytest.raises(ValueError, match="Unsupported individual report type"):
        exporter.export_individual_json_report(
            tmp_path,
            "report-1",
            "archive",
        )

def test_calculate_summary_uses_independent_metric_denominators():
    runs = {
        "run-1": {
            "agent_success": True,
            "evaluation_passed": True,
        },
        "run-2": {
            "agent_success": False,
            "evaluation_passed": None,
        },
        "run-3": {
            "agent_success": None,
            "evaluation_passed": True,
        },
        "run-4": {},
    }

    summary = exporter.calculate_summary(runs)

    assert summary["runs"] == 4
    assert summary["execution_successes"] == 1
    assert summary["execution_evaluated"] == 2
    assert summary["evaluation_passed"] == 2
    assert summary["evaluated"] == 2
    assert summary["end_to_end"] == 1
    assert summary["end_to_end_evaluated"] == 1

def test_calculate_summary_derives_end_to_end_outcomes():
    runs = {
        "run-1": {
            "agent_success": True,
            "evaluation_passed": True,
        },
        "run-2": {
            "agent_success": True,
            "evaluation_passed": False,
        },
        "run-3": {
            "agent_success": False,
            "evaluation_passed": True,
        },
        "run-4": {
            "agent_success": False,
            "evaluation_passed": False,
        },
    }

    summary = exporter.calculate_summary(runs)

    assert summary["end_to_end"] == 1
    assert summary["end_to_end_evaluated"] == 4

def test_calculate_summary_prefers_explicit_end_to_end_outcomes():
    runs = {
        "run-1": {
            "agent_success": True,
            "evaluation_passed": True,
            "end_to_end_success": False,
        },
        "run-2": {
            "agent_success": False,
            "evaluation_passed": False,
            "end_to_end_success": True,
        },
        "run-3": {
            "agent_success": True,
            "evaluation_passed": True,
            "end_to_end_success": "true",
        },
    }

    summary = exporter.calculate_summary(runs)

    assert summary["end_to_end"] == 1
    assert summary["end_to_end_evaluated"] == 2

def test_calculate_summary_excludes_booleans_from_numeric_totals():
    runs = {
        "run-1": {
            "_input_tokens": 100,
            "_output_tokens": 50,
            "_total_tokens": 150,
            "agent_result": {"duration_seconds": 10},
        },
        "run-2": {
            "_input_tokens": True,
            "_output_tokens": False,
            "_total_tokens": True,
            "agent_result": {"duration_seconds": True},
        },
        "run-3": {
            "_input_tokens": 20,
            "_output_tokens": 30,
            "_total_tokens": 50,
            "agent_result": {"duration_seconds": 20},
        },
    }

    summary = exporter.calculate_summary(runs)

    assert summary["input_tokens"] == 120
    assert summary["output_tokens"] == 80
    assert summary["total_tokens"] == 200
    assert summary["average_duration"] == 15

def test_calculate_summary_returns_none_without_numeric_data():
    runs = {
        "run-1": {
            "_input_tokens": None,
            "_output_tokens": "unknown",
            "_total_tokens": True,
            "agent_result": {"duration_seconds": None},
        },
    }

    summary = exporter.calculate_summary(runs)

    assert summary["input_tokens"] is None
    assert summary["output_tokens"] is None
    assert summary["total_tokens"] is None
    assert summary["average_duration"] is None    

def test_discover_archive_handles_non_dict_manifest(tmp_path):
    experiment_dir = tmp_path / "experiments" / "exp-1"
    result_dir = experiment_dir / "runs" / "run-1"
    result_dir.mkdir(parents=True)

    (experiment_dir / "experiment.json").write_text(
        json.dumps({
            "experiment_id": "exp-1",
            "runs": [{"run_id": "run-1"}],
        }),
        encoding="utf-8",
    )

    (experiment_dir / "experiment_manifest.json").write_text(
        "[]",
        encoding="utf-8",
    )

    (result_dir / "result.json").write_text(
        json.dumps({"run_id": "run-1"}),
        encoding="utf-8",
    )

    archive = exporter.discover_archive(tmp_path)

    assert len(archive["runs"]) == 1
    assert archive["experiments"][0]["status"] == "Unknown"

def test_discover_archive_counts_declared_runs_only(tmp_path):
    experiment_dir = tmp_path / "experiments" / "exp-1"
    experiment_dir.mkdir(parents=True)

    (experiment_dir / "experiment.json").write_text(
        json.dumps({
            "experiment_id": "exp-1",
            "runs": [
                {"run_id": "run-1"},
                {"run_id": "run-2"},
                None,
                "invalid",
            ],
        }),
        encoding="utf-8",
    )

    archive = exporter.discover_archive(tmp_path)

    assert archive["experiments"][0]["run_count"] == 2
    assert len(archive["issues"]["missing_results"]) == 2

def test_discover_archive_keeps_first_duplicate_run(tmp_path):
    experiment_dir = tmp_path / "experiments" / "exp-1"
    result_dir = experiment_dir / "runs" / "run-1"
    standalone_dir = tmp_path / "run-1"

    result_dir.mkdir(parents=True)
    standalone_dir.mkdir(parents=True)

    (experiment_dir / "experiment.json").write_text(
        json.dumps({
            "experiment_id": "exp-1",
            "provider": "groq",
            "runs": [{"run_id": "run-1"}],
        }),
        encoding="utf-8",
    )

    (result_dir / "result.json").write_text(
        json.dumps({"run_id": "run-1", "marker": "experiment"}),
        encoding="utf-8",
    )

    (standalone_dir / "result.json").write_text(
        json.dumps({"run_id": "run-1", "marker": "standalone"}),
        encoding="utf-8",
    )

    archive = exporter.discover_archive(tmp_path)

    assert archive["runs"]["run-1"]["marker"] == "experiment"
    assert archive["runs"]["run-1"]["_source"] == "experiment"
    assert archive["issues"]["duplicate_run_ids"] == ["run-1"]

def test_discover_archive_filters_runs_without_changing_inventory(tmp_path):
    for run_id, provider in [
        ("run-1", "groq"),
        ("run-2", "gemini"),
    ]:
        run_dir = tmp_path / run_id
        run_dir.mkdir()

        (run_dir / "result.json").write_text(
            json.dumps({
                "run_id": run_id,
                "provider": provider,
                "model": "test-model",
            }),
            encoding="utf-8",
        )

    archive = exporter.discover_archive(
        tmp_path,
        provider="groq",
    )

    assert list(archive["runs"]) == ["run-1"]
    assert archive["total_discovered"] == 2
    assert archive["inventory"]["result_files"] == 2

def test_discover_archive_excludes_unknown_metadata_from_filters(tmp_path):
    for run_id, metadata in [
        ("run-1", {"provider": "groq", "model": "test-model"}),
        ("run-2", {"model": "test-model"}),
        ("run-3", {"provider": "groq"}),
    ]:
        run_dir = tmp_path / run_id
        run_dir.mkdir()

        (run_dir / "result.json").write_text(
            json.dumps({"run_id": run_id, **metadata}),
            encoding="utf-8",
        )

    archive = exporter.discover_archive(
        tmp_path,
        provider="groq",
        model="test-model",
    )

    assert list(archive["runs"]) == ["run-1"]
    assert archive["missing_provider"] == 1
    assert archive["missing_model"] == 1
    assert archive["total_discovered"] == 3

def test_discover_archive_uses_chronological_experiment_start(tmp_path):
    experiment_dir = tmp_path / "experiments" / "exp-1"
    experiment_dir.mkdir(parents=True)

    runs = [
        {
            "run_id": "run-1",
            "started_at": "2026-12-15T10:00:00+05:00",
        },
        {
            "run_id": "run-2",
            "started_at": "2026-12-15T06:00:00+00:00",
        },
    ]

    (experiment_dir / "experiment.json").write_text(
        json.dumps({
            "experiment_id": "exp-1",
            "runs": runs,
        }),
        encoding="utf-8",
    )

    for run in runs:
        result_dir = experiment_dir / "runs" / run["run_id"]
        result_dir.mkdir(parents=True)

        (result_dir / "result.json").write_text(
            json.dumps(run),
            encoding="utf-8",
        )

    archive = exporter.discover_archive(tmp_path)

    assert archive["experiments"][0]["started_at"] == (
        "2026-12-15T10:00:00+05:00"
    )
def test_discover_archive_ignores_invalid_experiment_timestamps(tmp_path):
    experiment_dir = tmp_path / "experiments" / "exp-1"
    experiment_dir.mkdir(parents=True)

    runs = [
        {"run_id": "run-1", "started_at": 12345},
        {"run_id": "run-2", "started_at": ["invalid"]},
        {"run_id": "run-3", "started_at": "not-a-timestamp"},
        {"run_id": "run-4", "started_at": "2026-12-15T10:00:00+00:00"},
    ]

    (experiment_dir / "experiment.json").write_text(
        json.dumps({
            "experiment_id": "exp-1",
            "runs": runs,
        }),
        encoding="utf-8",
    )

    for run in runs:
        result_dir = experiment_dir / "runs" / run["run_id"]
        result_dir.mkdir(parents=True)

        (result_dir / "result.json").write_text(
            json.dumps(run),
            encoding="utf-8",
        )

    archive = exporter.discover_archive(tmp_path)

    assert archive["experiments"][0]["started_at"] == (
        "2026-12-15T10:00:00+00:00"
    )    

def test_discover_archive_rejects_external_result_path(tmp_path):
    archive_dir = tmp_path / "archive"
    experiment_dir = archive_dir / "experiments" / "exp-1"
    experiment_dir.mkdir(parents=True)

    external_result = tmp_path / "external-result.json"
    external_result.write_text(
        json.dumps({"run_id": "run-1", "secret": "external"}),
        encoding="utf-8",
    )

    (experiment_dir / "experiment.json").write_text(
        json.dumps({
            "experiment_id": "exp-1",
            "runs": [{
                "run_id": "run-1",
                "result_file": str(external_result),
            }],
        }),
        encoding="utf-8",
    )

    archive = exporter.discover_archive(archive_dir)

    assert "run-1" not in archive["runs"]
    assert len(archive["issues"]["missing_results"]) == 1

def test_discover_archive_rejects_symlink_to_external_result(tmp_path):
    archive_dir = tmp_path / "archive"
    experiment_dir = archive_dir / "experiments" / "exp-1"
    experiment_dir.mkdir(parents=True)

    external_result = tmp_path / "external-result.json"
    external_result.write_text(
        json.dumps({"run_id": "run-1", "secret": "external"}),
        encoding="utf-8",
    )

    linked_result = experiment_dir / "external-link.json"
    linked_result.symlink_to(external_result)

    (experiment_dir / "experiment.json").write_text(
        json.dumps({
            "experiment_id": "exp-1",
            "runs": [{
                "run_id": "run-1",
                "result_file": "external-link.json",
            }],
        }),
        encoding="utf-8",
    )

    archive = exporter.discover_archive(archive_dir)

    assert "run-1" not in archive["runs"]
    assert len(archive["issues"]["missing_results"]) == 1

def test_discover_archive_keeps_mixed_experiment_when_run_matches_filter(
    tmp_path,
):
    archive_dir = tmp_path / "archive"
    experiment_dir = archive_dir / "experiments" / "exp-1"
    experiment_dir.mkdir(parents=True)

    (experiment_dir / "experiment.json").write_text(
        json.dumps({
            "experiment_id": "exp-1",
            "provider": "groq",
            "model": "model-a",
            "runs": [
                {
                    "run_id": "run-1",
                    "provider": "gemini",
                    "model": "model-b",
                    "result_file": "runs/run-1/result.json",
                },
                {
                    "run_id": "run-2",
                    "provider": "groq",
                    "model": "model-a",
                    "result_file": "runs/run-2/result.json",
                },
            ],
        }),
        encoding="utf-8",
    )

    for run_id, provider, model in [
        ("run-1", "gemini", "model-b"),
        ("run-2", "groq", "model-a"),
    ]:
        result_dir = experiment_dir / "runs" / run_id
        result_dir.mkdir(parents=True)
        (result_dir / "result.json").write_text(
            json.dumps({
                "run_id": run_id,
                "provider": provider,
                "model": model,
            }),
            encoding="utf-8",
        )

    archive = exporter.discover_archive(
        archive_dir,
        provider="gemini",
    )

    assert set(archive["runs"]) == {"run-1"}
    assert [item["id"] for item in archive["experiments"]] == ["exp-1"]

def test_discover_archive_uses_directory_name_for_missing_experiment_id(
    tmp_path,
):
    archive_dir = tmp_path / "archive"
    experiment_dir = archive_dir / "experiments" / "exp-1"
    result_dir = experiment_dir / "runs" / "run-1"
    result_dir.mkdir(parents=True)

    (experiment_dir / "experiment.json").write_text(
        json.dumps({
            "experiment_id": None,
            "provider": "groq",
            "model": "model-a",
            "runs": [{
                "run_id": "run-1",
                "result_file": "runs/run-1/result.json",
            }],
        }),
        encoding="utf-8",
    )

    (result_dir / "result.json").write_text(
        json.dumps({
            "run_id": "run-1",
            "provider": "groq",
            "model": "model-a",
        }),
        encoding="utf-8",
    )

    archive = exporter.discover_archive(
        archive_dir,
        provider="groq",
    )

    assert archive["experiments"][0]["id"] == "exp-1"

def test_discover_archive_handles_duplicate_experiment_ids(tmp_path):
    archive_dir = tmp_path / "archive"
    experiments_dir = archive_dir / "experiments"

    for directory_name, provider in [
        ("exp-1", "groq"),
        ("exp-2", "gemini"),
    ]:
        experiment_dir = experiments_dir / directory_name
        result_dir = experiment_dir / "runs" / f"run-{directory_name}"
        result_dir.mkdir(parents=True)

        (experiment_dir / "experiment.json").write_text(
            json.dumps({
                "experiment_id": "duplicate-id",
                "provider": provider,
                "model": "model-a",
                "runs": [{
                    "run_id": f"run-{directory_name}",
                    "result_file": (
                        f"runs/run-{directory_name}/result.json"
                    ),
                }],
            }),
            encoding="utf-8",
        )

        (result_dir / "result.json").write_text(
            json.dumps({
                "run_id": f"run-{directory_name}",
                "provider": provider,
                "model": "model-a",
            }),
            encoding="utf-8",
        )

    archive = exporter.discover_archive(archive_dir)

    assert len(archive["experiments"]) == 2
    assert len(archive["runs"]) == 2
    assert {
        record["_experiment_id"]
        for record in archive["runs"].values()
    } == {"duplicate-id"}

def test_discover_archive_filters_duplicate_experiment_ids_by_directory(
    tmp_path,
):
    archive_dir = tmp_path / "archive"
    experiments_dir = archive_dir / "experiments"

    for directory_name, provider in [
        ("exp-1", "groq"),
        ("exp-2", "gemini"),
    ]:
        experiment_dir = experiments_dir / directory_name
        result_dir = experiment_dir / "runs" / "run-1"
        result_dir.mkdir(parents=True)

        (experiment_dir / "experiment.json").write_text(
            json.dumps({
                "experiment_id": "duplicate-id",
                "provider": provider,
                "model": "model-a",
                "runs": [{
                    "run_id": f"run-{directory_name}",
                    "result_file": "runs/run-1/result.json",
                }],
            }),
            encoding="utf-8",
        )

        (result_dir / "result.json").write_text(
            json.dumps({
                "run_id": f"run-{directory_name}",
                "provider": provider,
                "model": "model-a",
            }),
            encoding="utf-8",
        )

    archive = exporter.discover_archive(
        archive_dir,
        provider="gemini",
    )

    assert set(archive["runs"]) == {"run-exp-2"}
    assert len(archive["experiments"]) == 1
    assert archive["experiments"][0]["provider"] == "gemini"

def test_discover_archive_returns_none_for_only_invalid_experiment_timestamps(
    tmp_path,
):
    archive_dir = tmp_path / "archive"
    experiment_dir = archive_dir / "experiments" / "exp-1"
    runs_dir = experiment_dir / "runs"

    for index, timestamp in enumerate([
        12345,
        ["invalid"],
        "not-a-timestamp",
    ]):
        result_dir = runs_dir / f"run-{index}"
        result_dir.mkdir(parents=True)

        (result_dir / "result.json").write_text(
            json.dumps({
                "run_id": f"run-{index}",
                "provider": "groq",
                "model": "model-a",
                "started_at": timestamp,
            }),
            encoding="utf-8",
        )

    (experiment_dir / "experiment.json").write_text(
        json.dumps({
            "experiment_id": "exp-1",
            "provider": "groq",
            "model": "model-a",
            "runs": [
                {
                    "run_id": f"run-{index}",
                    "result_file": f"runs/run-{index}/result.json",
                }
                for index in range(3)
            ],
        }),
        encoding="utf-8",
    )

    archive = exporter.discover_archive(archive_dir)

    assert len(archive["experiments"]) == 1
    assert archive["experiments"][0]["started_at"] is None

def test_discover_archive_rejects_symlinked_experiment_directory(
    tmp_path,
):
    archive_dir = tmp_path / "archive"
    experiments_dir = archive_dir / "experiments"
    experiments_dir.mkdir(parents=True)

    external_dir = tmp_path / "external"
    result_dir = external_dir / "runs" / "run-1"
    result_dir.mkdir(parents=True)

    (external_dir / "experiment.json").write_text(
        json.dumps({
            "experiment_id": "external-exp",
            "runs": [{"run_id": "run-1"}],
        }),
        encoding="utf-8",
    )

    (result_dir / "result.json").write_text(
        json.dumps({"run_id": "run-1", "provider": "groq"}),
        encoding="utf-8",
    )

    (experiments_dir / "exp-link").symlink_to(
        external_dir,
        target_is_directory=True,
    )

    archive = exporter.discover_archive(archive_dir)

    assert "run-1" not in archive["runs"]

def test_discover_archive_handles_unhashable_standalone_run_id(
    tmp_path,
):
    archive_dir = tmp_path / "archive"
    run_dir = archive_dir / "run-1"
    run_dir.mkdir(parents=True)

    (run_dir / "result.json").write_text(
        json.dumps({
            "run_id": ["invalid"],
            "provider": "groq",
            "model": "model-a",
        }),
        encoding="utf-8",
    )

    archive = exporter.discover_archive(archive_dir)

    assert set(archive["runs"]) == {"run-1"}

def test_discover_archive_rejects_symlinked_fallback_runs_directory(
    tmp_path,
):
    archive_dir = tmp_path / "archive"
    experiment_dir = archive_dir / "experiments" / "exp-1"
    experiment_dir.mkdir(parents=True)

    external_runs = tmp_path / "external-runs"
    result_dir = external_runs / "run-1"
    result_dir.mkdir(parents=True)

    (result_dir / "result.json").write_text(
        json.dumps({
            "run_id": "run-1",
            "provider": "groq",
            "model": "model-a",
        }),
        encoding="utf-8",
    )

    (experiment_dir / "runs").symlink_to(
        external_runs,
        target_is_directory=True,
    )

    (experiment_dir / "experiment.json").write_text(
        json.dumps({
            "experiment_id": "exp-1",
            "runs": [{"run_id": "run-1"}],
        }),
        encoding="utf-8",
    )

    archive = exporter.discover_archive(archive_dir)

    assert "run-1" not in archive["runs"]


def test_discover_archive_rejects_run_id_path_traversal(
    tmp_path,
):
    archive_dir = tmp_path / "archive"
    experiment_dir = archive_dir / "experiments" / "exp-1"
    experiment_dir.mkdir(parents=True)

    external_dir = tmp_path / "outside-run"
    external_dir.mkdir()

    (external_dir / "result.json").write_text(
        json.dumps({
            "run_id": "outside-run",
            "provider": "groq",
            "model": "model-a",
        }),
        encoding="utf-8",
    )

    (experiment_dir / "experiment.json").write_text(
        json.dumps({
            "experiment_id": "exp-1",
            "runs": [{
                "run_id": "../../../../outside-run",
            }],
        }),
        encoding="utf-8",
    )

    archive = exporter.discover_archive(archive_dir)

    assert "outside-run" not in archive["runs"]

def test_discover_archive_rejects_external_standalone_result_symlink(
    tmp_path,
):
    archive_dir = tmp_path / "archive"
    run_dir = archive_dir / "run-1"
    run_dir.mkdir(parents=True)

    external_result = tmp_path / "external-result.json"
    external_result.write_text(
        json.dumps({
            "run_id": "run-1",
            "provider": "groq",
            "model": "model-a",
        }),
        encoding="utf-8",
    )

    (run_dir / "result.json").symlink_to(external_result)

    archive = exporter.discover_archive(archive_dir)

    assert "run-1" not in archive["runs"]
    assert archive["inventory"]["result_files"] == 0

def test_discover_archive_rejects_external_experiment_metadata_symlink(
    tmp_path,
):
    archive_dir = tmp_path / "archive"
    experiment_dir = archive_dir / "experiments" / "exp-1"
    experiment_dir.mkdir(parents=True)

    external_experiment = tmp_path / "external-experiment.json"
    external_experiment.write_text(
        json.dumps({
            "experiment_id": "external-exp",
            "runs": [],
        }),
        encoding="utf-8",
    )

    (experiment_dir / "experiment.json").symlink_to(
        external_experiment
    )

    archive = exporter.discover_archive(archive_dir)

    assert archive["experiments"] == []
    assert archive["inventory"]["experiment_records"] == 0

def test_discover_archive_counts_experiment_directories(tmp_path):
    experiments_dir = tmp_path / "experiments"
    (experiments_dir / "exp-1").mkdir(parents=True)
    (experiments_dir / "exp-2").mkdir()

    archive = exporter.discover_archive(tmp_path)

    assert archive["inventory"]["experiment_directories"] == 2

def test_discover_archive_rejects_symlinked_experiments_root(
    tmp_path,
):
    archive_dir = tmp_path / "archive"
    archive_dir.mkdir()

    external_dir = tmp_path / "external-experiments"
    experiment_dir = external_dir / "exp-1"
    experiment_dir.mkdir(parents=True)

    (experiment_dir / "experiment.json").write_text(
        json.dumps({
            "experiment_id": "external-exp",
            "runs": [],
        }),
        encoding="utf-8",
    )

    (experiment_dir / "experiment_manifest.json").write_text(
        json.dumps({"status": "completed"}),
        encoding="utf-8",
    )

    (archive_dir / "experiments").symlink_to(
        external_dir,
        target_is_directory=True,
    )

    archive = exporter.discover_archive(archive_dir)

    assert archive["experiments"] == []
    assert archive["inventory"]["experiment_directories"] == 0
    assert archive["inventory"]["experiment_records"] == 0
    assert archive["inventory"]["manifests"] == 0

def test_discover_archive_handles_invalid_result_path_types(
    tmp_path,
):
    experiment_dir = tmp_path / "experiments" / "exp-1"
    experiment_dir.mkdir(parents=True)

    (experiment_dir / "experiment.json").write_text(
        json.dumps({
            "experiment_id": "exp-1",
            "runs": [
                {"run_id": "run-int", "result_file": 123},
                {"run_id": "run-list", "result_file": ["invalid"]},
            ],
        }),
        encoding="utf-8",
    )

    archive = exporter.discover_archive(tmp_path)

    assert archive["runs"] == {}
    assert len(archive["issues"]["missing_results"]) == 2


def test_calculate_summary_handles_invalid_agent_result():
    summary = exporter.calculate_summary({
        "run-1": {
            "agent_result": ["invalid"],
        },
    })

    assert summary["runs"] == 1
    assert summary["average_duration"] is None

def test_build_run_export_rejects_external_prompt_symlink(tmp_path):
    runs_root = tmp_path / "runs"
    run_dir = runs_root / "run-1"
    run_dir.mkdir(parents=True)

    external_prompt = tmp_path / "external-prompt.txt"
    external_prompt.write_text("external secret", encoding="utf-8")
    (run_dir / "prompt.txt").symlink_to(external_prompt)

    result_file = run_dir / "result.json"
    result_file.write_text("{}", encoding="utf-8")

    exported = exporter.build_run_export(
        {
            "_result_file": str(result_file),
            "agent_result": {},
        },
        runs_root,
    )

    assert exported["artifacts"]["prompt"]["status"] != "available"
    assert exported["artifacts"]["prompt"]["content"] is None


def test_load_experiment_artifacts_rejects_external_metadata_symlinks(
    tmp_path,
):
    runs_root = tmp_path / "runs"
    experiment_dir = runs_root / "experiments" / "exp-1"
    experiment_dir.mkdir(parents=True)

    external_metadata = tmp_path / "external.json"
    external_metadata.write_text('{"secret": true}', encoding="utf-8")

    (experiment_dir / "experiment.json").symlink_to(external_metadata)
    (experiment_dir / "experiment_manifest.json").symlink_to(
        external_metadata
    )

    artifacts = exporter.load_experiment_artifacts(runs_root, "exp-1")

    assert artifacts["experiment"]["status"] != "available"
    assert artifacts["manifest"]["status"] != "available"

def test_individual_csv_handles_malformed_agent_result(tmp_path, monkeypatch):
    monkeypatch.setattr(
        exporter,
        "build_run_report_export",
        lambda *args: {
            "run": {
                "record": {
                    "run_id": "run-1",
                    "agent_result": "invalid",
                }
            }
        },
    )

    output = exporter.export_individual_csv_report(
        tmp_path, "run-1", "benchmark_run"
    )

    assert output.is_file()


def test_individual_text_handles_malformed_agent_result():
    report = {
        "report_type": "benchmark_run",
        "run": {
            "record": {
                "run_id": "run-1",
                "agent_result": ["invalid"],
            },
            "artifacts": {},
        },
    }

    text = exporter.build_individual_text_report(report)

    assert "run-1" in text

@pytest.mark.parametrize(
    "report",
    [
        {
            "report_type": "benchmark_experiment",
            "summary": ["invalid"],
            "runs": [],
        },
        {
            "report_type": "benchmark_run",
            "run": {
                "record": {},
                "artifacts": ["invalid"],
            },
        },
        {
            "report_type": "benchmark_run",
            "run": {
                "record": {},
                "artifacts": {
                    "agent_response": "invalid",
                },
            },
        },
    ],
)
def test_individual_text_handles_malformed_nested_data(report):
    text = exporter.build_individual_text_report(report)
    assert "TAMESHI BENCHMARK REPORT" in text

def test_individual_html_ignores_non_boolean_evaluation_results(
    tmp_path,
    monkeypatch,
):
    data = {
        "report_type": "benchmark_run",
        "run": {
            "record": {
                "run_id": "run-1",
                "agent_success": True,
                "evaluation_passed": "false",
                "end_to_end_success": None,
            },
            "artifacts": {},
        },
    }

    monkeypatch.setattr(
        exporter,
        "build_run_report_export",
        lambda *_: data,
    )

    output = exporter.export_individual_html_report(
        tmp_path,
        "run-1",
        "benchmark_run",
    )

    content = output.read_text(encoding="utf-8")

    assert 'evalPassed: typeof r.evaluation_passed === "boolean"' in content
    assert '"evaluation_passed": "false"' in content

def test_archive_html_ignores_non_boolean_evaluation_results(
    tmp_path,
    monkeypatch,
):
    data = {
        "generated_at": "test",
        "summary": {},
        "experiments": [],
        "inventory": {},
        "issues": {},
        "runs": [{
            "record": {
                "run_id": "run-1",
                "agent_success": True,
                "evaluation_passed": "false",
                "end_to_end_success": None,
            },
            "artifacts": {},
        }],
    }

    monkeypatch.setattr(
        exporter,
        "build_archive_export",
        lambda **_: data,
    )

    output = exporter.export_html_report(tmp_path)
    content = output.read_text(encoding="utf-8")

    assert 'evalPassed: r.evaluation_passed ?? null' not in content
    assert 'typeof r.evaluation_passed === "boolean"' in content


def test_archive_html_includes_experiment_statistical_comparisons(
    tmp_path,
    monkeypatch,
):
    data = {
        "generated_at": "test",
        "summary": {},
        "inventory": {},
        "issues": {},
        "runs": [],
        "experiments": [
            {
                "summary": {"id": "exp-1"},
                "artifacts": {},
                "statistical_comparison": {
                    "status": "available",
                    "method": "hierarchical_paired_bootstrap",
                    "confidence_level": 0.95,
                    "comparisons": {
                        "skill_vs_control": {
                            "priority": "primary",
                            "comparator": "control",
                            "effect_pp": 15.0,
                            "ci_lower_pp": 5.0,
                            "ci_upper_pp": 25.0,
                            "verdict": "helped",
                        },
                    },
                },
            },
            {
                "summary": {"id": "exp-2"},
                "artifacts": {},
                "statistical_comparison": {
                    "status": "unavailable",
                    "method": "hierarchical_paired_bootstrap",
                    "confidence_level": 0.95,
                    "unavailable_reason": "Original artifact is missing.",
                    "comparisons": {},
                },
            },
        ],
    }

    monkeypatch.setattr(
        exporter,
        "build_archive_export",
        lambda **_: data,
    )

    output = exporter.export_html_report(tmp_path)
    content = output.read_text(encoding="utf-8")

    # The archive renderer includes the comparison section per experiment.
    assert '"statistical_comparison"' in content
    assert '"id": "exp-1"' in content
    assert '"id": "exp-2"' in content
    assert '"effect_pp": 15.0' in content
    assert '"verdict": "helped"' in content
    assert "Original artifact is missing." in content

    # The client-side renderer actually consumes the per-experiment data.
    assert "function statisticalComparisonBlock(comparisonData)" in content
    assert "statisticalComparisonBlock(item.statistical_comparison)" in content
    assert '"Statistical comparison"' in content


def test_archive_html_handles_malformed_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(
        exporter,
        "build_archive_export",
        lambda **_: {
            "generated_at": "test",
            "summary": {},
            "experiments": [],
            "runs": "invalid",
            "inventory": {},
            "issues": {},
            "experiments": [{
                        "summary": "invalid",
                        "artifacts": "invalid",
                    }],
        },
    )

    output = exporter.export_html_report(tmp_path)

    content = output.read_text(encoding="utf-8")
    assert "Array.isArray(data.runs)" in content
    assert "Array.isArray(data.experiments)" in content
    assert "const s = obj(item.summary);" in content
    assert "const arts = obj(item.artifacts);" in content
    assert "obj(arts.manifest).status" in content      # was "obj(arts[k]).status"
    assert "obj(arts.experiment).status" in content

def test_task_summary_lines_include_observation_metrics():
    lines = exporter._task_summary_lines([
        {
            "task_id": "hello_world",
            "summary": {
                "baseline": {
                    "scheduled_runs": 3,
                    "valid_observations": 2,
                    "invalid_observations": 1,
                    "observation_coverage": 2 / 3,
                    "valid_observation_pass_rate": 0.5,
                }
            },
        }
    ])

    assert any("hello_world | baseline | 3 | 2 | 1" in line for line in lines)
    assert any("66.7%" in line and "50.0%" in line for line in lines)


def test_task_summary_lines_handles_malformed_data():
    assert exporter._task_summary_lines(None) == []
    assert exporter._task_summary_lines([None, {"task_id": "bad"}]) == []

def test_discover_archive_preserves_suite_metadata(tmp_path):
    experiment_dir = tmp_path / "experiments" / "suite-1"
    experiment_dir.mkdir(parents=True)

    tasks = [
        {
            "task_id": "buggy_calculator",
            "sha256": "hash-1",
            "summary": {
                "baseline": {"scheduled_runs": 1},
                "skill": {"scheduled_runs": 1},
                "control": {"scheduled_runs": 1},
            },
        },
        {
            "task_id": "buggy_transaction_processor",
            "sha256": "hash-2",
            "summary": {
                "baseline": {"scheduled_runs": 1},
                "skill": {"scheduled_runs": 1},
                "control": {"scheduled_runs": 1},
            },
        },
        {
            "task_id": "hello_world",
            "sha256": "hash-3",
            "summary": {
                "baseline": {"scheduled_runs": 1},
                "skill": {"scheduled_runs": 1},
                "control": {"scheduled_runs": 1},
            },
        },
    ]

    (experiment_dir / "experiment.json").write_text(
        json.dumps({
            "experiment_id": "suite-1",
            "experiment_type": "suite",
            "task_id": None,
            "provider": "groq",
            "model": "openai/gpt-oss-20b",
            "repetitions": 1,
            "tasks": tasks,
            "runs": [],
        })
    )

    (experiment_dir / "experiment_manifest.json").write_text(
        json.dumps({"status": "completed"})
    )

    archive = exporter.discover_archive(tmp_path)

    discovered = next(
        item for item in archive["experiments"]
        if item["id"] == "suite-1"
    )

    assert discovered["experiment_type"] == "suite"
    assert len(discovered["tasks"]) == 3
    assert [
        task["task_id"] for task in discovered["tasks"]
    ] == [
        "buggy_calculator",
        "buggy_transaction_processor",
        "hello_world",
    ]

    assert (
        discovered["tasks"][0]["summary"]["skill"]["scheduled_runs"]
        == 1
    )

def test_discover_archive_defaults_legacy_experiment_to_single(tmp_path):
    experiment_dir = tmp_path / "experiments" / "legacy-1"
    experiment_dir.mkdir(parents=True)

    (experiment_dir / "experiment.json").write_text(
        json.dumps({
            "experiment_id": "legacy-1",
            "task_id": "hello_world",
            "provider": "groq",
            "model": "openai/gpt-oss-20b",
            "repetitions": 1,
            "runs": [],
        })
    )

    (experiment_dir / "experiment_manifest.json").write_text(
        json.dumps({"status": "completed"})
    )

    archive = exporter.discover_archive(tmp_path)

    discovered = next(
        item for item in archive["experiments"]
        if item["id"] == "legacy-1"
    )

    assert discovered["experiment_type"] == "single"
    assert discovered["tasks"] == []
    assert discovered["task"] == "hello_world"

def test_build_experiment_report_export_uses_canonical_experiment_data(
    tmp_path,
    monkeypatch,
):
    experiment_data = {
        "task_id": "task-1",
        "repetitions": 2,
        "seed": 42,
        "tasks": [{"task_id": "task-1"}],
    }

    experiment_dir = tmp_path / "experiments" / "experiment-1"
    experiment_dir.mkdir(parents=True)
    (experiment_dir / "experiment.json").write_text(
        json.dumps(experiment_data),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        exporter,
        "discover_archive",
        lambda *args, **kwargs: {
            "runs": {},
            "experiments": [{"id": "experiment-1"}],
        },
    )

    expected_comparison = {
        "schema_version": 1,
        "status": "available",
        "comparisons": {"skill_vs_control": {"effect_pp": 15.0}},
    }
    received = {}

    def fake_build_comparison(data):
        received["experiment"] = data
        return expected_comparison

    monkeypatch.setattr(
        exporter,
        "build_statistical_comparison",
        fake_build_comparison,
    )

    result = exporter.build_experiment_report_export(
        tmp_path,
        "experiment-1",
    )

    assert received["experiment"] == experiment_data
    assert result["statistical_comparison"] is expected_comparison

@pytest.mark.parametrize("artifact_status", ["missing", "unreadable"])
def test_build_experiment_report_export_without_readable_artifact(
    tmp_path,
    monkeypatch,
    artifact_status,
):
    monkeypatch.setattr(
        exporter,
        "discover_archive",
        lambda *args, **kwargs: {
            "runs": {},
            "experiments": [{"id": "experiment-1"}],
        },
    )

    monkeypatch.setattr(
        exporter,
        "load_experiment_artifacts",
        lambda *args, **kwargs: {
            "experiment": {
                "status": artifact_status,
                "data": None,
            },
            "manifest": {
                "status": "missing",
                "data": None,
            },
        },
    )

    def unexpected_comparison_call(*args, **kwargs):
        raise AssertionError(
            "Statistics must not be calculated without canonical data."
        )

    monkeypatch.setattr(
        exporter,
        "build_statistical_comparison",
        unexpected_comparison_call,
    )

    result = exporter.build_experiment_report_export(
        tmp_path,
        "experiment-1",
    )

    comparison = result["statistical_comparison"]

    assert comparison["status"] == "unavailable"
    assert comparison["comparisons"] == {}
    assert comparison["sampling_unit"] == "task"
    assert comparison["task_weighting"] == "equal"
    assert result["artifacts"]["experiment"]["status"] == artifact_status

def test_calculate_summary_separates_valid_and_invalid_observations():
    runs = {
        "run-1": {
            "observation_valid": True,
            "end_to_end_success": True,
            "condition": "skill",
            "provider": "groq",
            "model": "model-a",
            "task_id": "task-a",
        },
        "run-2": {
            "observation_valid": True,
            "end_to_end_success": False,
            "condition": "skill",
            "provider": "groq",
            "model": "model-a",
            "task_id": "task-a",
        },
        "run-3": {
            "observation_valid": False,
            "end_to_end_success": False,
            "failure_category": "timeout",
            "condition": "control",
            "provider": "gemini",
            "model": "model-b",
            "task_id": "task-b",
        },
    }

    summary = exporter.calculate_summary(runs)

    assert summary["valid_observations"] == 2
    assert summary["invalid_observations"] == 1
    assert summary["valid_observation_passes"] == 1
    assert summary["valid_observation_pass_rate"] == 0.5
    assert summary["invalid_observation_categories"] == {
        "timeout": 1,
    }


def test_calculate_summary_defaults_legacy_runs_to_valid():
    summary = exporter.calculate_summary({
        "run-1": {
            "end_to_end_success": True,
        },
        "run-2": {
            "end_to_end_success": False,
        },
    })

    assert summary["valid_observations"] == 2
    assert summary["invalid_observations"] == 0
    assert summary["valid_observation_passes"] == 1
    assert summary["valid_observation_pass_rate"] == 0.5


def test_calculate_summary_handles_unknown_valid_end_to_end_outcome():
    summary = exporter.calculate_summary({
        "run-1": {
            "observation_valid": True,
            "agent_success": None,
            "evaluation_passed": None,
        },
        "run-2": {
            "observation_valid": False,
            "failure_category": "infrastructure",
        },
    })

    assert summary["valid_observations"] == 1
    assert summary["invalid_observations"] == 1
    assert summary["valid_observation_passes"] == 0
    assert summary["valid_observation_pass_rate"] == 0.0


def test_calculate_summary_groups_observations():
    summary = exporter.calculate_summary({
        "run-1": {
            "observation_valid": True,
            "end_to_end_success": True,
            "condition": "skill",
            "provider": "groq",
            "model": "model-a",
            "task_id": "task-a",
        },
        "run-2": {
            "observation_valid": False,
            "failure_category": "timeout",
            "condition": "skill",
            "provider": "groq",
            "model": "model-a",
            "task_id": "task-a",
        },
        "run-3": {
            "observation_valid": True,
            "end_to_end_success": False,
            "condition": "control",
            "provider": "gemini",
            "model": "model-b",
            "task_id": "task-b",
        },
    })

    skill = summary["by_condition"]["skill"]

    assert skill["observations"] == 2
    assert skill["valid_observations"] == 1
    assert skill["invalid_observations"] == 1
    assert skill["valid_observation_passes"] == 1
    assert skill["valid_observation_pass_rate"] == 1.0

    assert summary["by_provider"]["groq"]["observations"] == 2
    assert summary["by_model"]["model-b"]["observations"] == 1
    assert summary["by_task"]["task-a"]["observations"] == 2


def test_calculate_summary_groups_missing_metadata_as_unknown():
    summary = exporter.calculate_summary({
        "run-1": {
            "observation_valid": True,
            "end_to_end_success": True,
        },
    })

    assert summary["by_condition"]["Unknown"]["observations"] == 1
    assert summary["by_provider"]["Unknown"]["observations"] == 1
    assert summary["by_model"]["Unknown"]["observations"] == 1
    assert summary["by_task"]["Unknown"]["observations"] == 1


def test_calculate_summary_empty_archive():
    summary = exporter.calculate_summary({})

    assert summary["runs"] == 0
    assert summary["valid_observations"] == 0
    assert summary["invalid_observations"] == 0
    assert summary["valid_observation_passes"] == 0
    assert summary["valid_observation_pass_rate"] is None
    assert summary["invalid_observation_categories"] == {}
    assert summary["by_condition"] == {}
    assert summary["by_provider"] == {}
    assert summary["by_model"] == {}
    assert summary["by_task"] == {}

def test_discover_archive_merges_experiment_run_metadata(tmp_path):
    experiment_dir = tmp_path / "experiments" / "exp-1"
    result_dir = experiment_dir / "runs" / "run-1"
    result_dir.mkdir(parents=True)

    (experiment_dir / "experiment.json").write_text(
        json.dumps({
            "experiment_id": "exp-1",
            "runs": [{
                "run_id": "run-1",
                "task_id": "task-a",
                "repetition": 2,
                "observation_valid": False,
                "failure_stage": "execution",
                "evaluation_failure_category": "timeout",
                "fatal_error": True,
                "failure_category": "infrastructure",
                "end_to_end_success": False,
            }],
        }),
        encoding="utf-8",
    )

    (result_dir / "result.json").write_text(
        json.dumps({
            "run_id": "run-1",
            "agent_success": None,
            "evaluation_passed": None,
        }),
        encoding="utf-8",
    )

    archive = exporter.discover_archive(tmp_path)
    record = archive["runs"]["run-1"]

    assert record["task_id"] == "task-a"
    assert record["repetition"] == 2
    assert record["observation_valid"] is False
    assert record["failure_stage"] == "execution"
    assert record["evaluation_failure_category"] == "timeout"
    assert record["fatal_error"] is True
    assert record["failure_category"] == "infrastructure"
    assert record["end_to_end_success"] is False


def test_discover_archive_defaults_legacy_experiment_run_to_valid(
    tmp_path,
):
    experiment_dir = tmp_path / "experiments" / "exp-1"
    result_dir = experiment_dir / "runs" / "run-1"
    result_dir.mkdir(parents=True)

    (experiment_dir / "experiment.json").write_text(
        json.dumps({
            "experiment_id": "exp-1",
            "runs": [{"run_id": "run-1"}],
        }),
        encoding="utf-8",
    )

    (result_dir / "result.json").write_text(
        json.dumps({"run_id": "run-1"}),
        encoding="utf-8",
    )

    archive = exporter.discover_archive(tmp_path)

    assert archive["runs"]["run-1"]["observation_valid"] is True

def test_build_kpi_cards_shows_validity_counts():
    summary = {
        "runs": 12,
        "valid_observations": 9,
        "invalid_observations": 3,
        "end_to_end": 7,
        "end_to_end_evaluated": 9,
        "total_tokens": 1500,
    }

    cards = build_kpi_cards(summary, 2, "blue")

    rendered = Console(record=True, width=120)
    for card in cards:
        rendered.print(card)

    output = rendered.export_text()

    assert "Valid observations" in output
    assert "Invalid observations" in output
    assert "9" in output
    assert "3" in output

def test_build_success_table_includes_valid_observation_rate():
    summary = {
        "execution_successes": 7,
        "execution_evaluated": 9,
        "evaluation_passed": 8,
        "evaluated": 9,
        "end_to_end": 6,
        "end_to_end_evaluated": 9,
        "valid_observation_passes": 5,
        "valid_observations": 7,
    }

    table = build_success_table(summary)

    rendered = Console(record=True, width=120)
    rendered.print(table)
    output = rendered.export_text()

    assert "Valid observation E2E" in output
    assert "5" in output
    assert "7" in output
    assert "71.4%" in output

def test_build_observation_validity_table_shows_invalid_categories():
    summary = {
        "valid_observations": 8,
        "invalid_observations": 2,
        "valid_observation_passes": 6,
        "valid_observation_pass_rate": 0.75,
        "invalid_observation_categories": {
            "timeout": 1,
            "infrastructure_error": 1,
        },
    }

    table = build_observation_validity_table(summary)

    rendered = Console(record=True, width=120)
    rendered.print(table)
    output = rendered.export_text()

    assert "Valid observations" in output
    assert "Invalid observations" in output
    assert "75.0%" in output
    assert "timeout" in output
    assert "infrastructure_error" in output


def test_build_observation_validity_table_handles_empty_archive():
    summary = {
        "valid_observations": 0,
        "invalid_observations": 0,
        "valid_observation_passes": 0,
        "valid_observation_pass_rate": None,
        "invalid_observation_categories": {},
    }

    table = build_observation_validity_table(summary)

    rendered = Console(record=True, width=120)
    rendered.print(table)
    output = rendered.export_text()

    assert "N/A" in output
    assert "0" in output

def test_build_grouped_observation_table_shows_counts_and_rate():
    groups = {
        "groq": {
            "observations": 10,
            "valid_observations": 8,
            "invalid_observations": 2,
            "valid_observation_passes": 6,
            "valid_observation_pass_rate": 0.75,
        },
        "gemini": {
            "observations": 5,
            "valid_observations": 5,
            "invalid_observations": 0,
            "valid_observation_passes": 4,
            "valid_observation_pass_rate": 0.8,
        },
    }

    table = build_grouped_observation_table(groups, "Provider")

    rendered = Console(record=True, width=120)
    rendered.print(table)
    output = rendered.export_text()

    assert "Provider" in output
    assert "Observations" in output
    assert "Valid" in output
    assert "Invalid" in output
    assert "groq" in output
    assert "gemini" in output
    assert "75.0%" in output
    assert "80.0%" in output


def test_build_grouped_observation_table_handles_empty_groups():
    table = build_grouped_observation_table({}, "Task")

    rendered = Console(record=True, width=120)
    rendered.print(table)
    output = rendered.export_text()

    assert "No data" in output

def test_build_condition_summary_separates_valid_and_invalid_runs():
    runs = {
        "run-1": {
            "condition": "skill",
            "observation_valid": True,
            "agent_success": True,
            "evaluation_passed": True,
            "end_to_end_success": True,
            "_total_tokens": 100,
        },
        "run-2": {
            "condition": "skill",
            "observation_valid": False,
            "failure_category": "timeout",
            "agent_success": False,
            "_total_tokens": 50,
        },
        "run-3": {
            "condition": "baseline",
            "observation_valid": True,
            "agent_success": False,
            "evaluation_passed": True,
            "end_to_end_success": False,
            "_total_tokens": 75,
        },
        "run-4": {
            "condition": "other",
            "observation_valid": True,
            "agent_success": True,
            "evaluation_passed": True,
            "end_to_end_success": True,
            "_total_tokens": 25,
        },
    }

    table = build_condition_summary(runs)

    rendered = Console(record=True, width=140)
    rendered.print(table)
    output = rendered.export_text()

    assert "Condition" in output
    assert "Valid E2E pass rate" in output
    assert "Skill" in output
    assert "Baseline" in output
    assert "other" in output

    # Skill: 2 runs, 1 valid, 1 invalid, 100% valid pass rate.
    assert "100.0%" in output

    # Baseline: 1 valid observation, 0 successful.
    assert "0.0%" in output
