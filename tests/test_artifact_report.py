
import json

import pytest
from io import StringIO
from rich.console import Console
from skilltest.artifact_report import (
    find_experiment,
    find_run,
    load_json,
)

from pathlib import Path
from rich.console import Group
from rich.text import Text
from unittest.mock import patch
from skilltest.artifact_report import (
    build_agent_response,
    build_prompt,
    build_tool_calls,
    display_experiment_artifacts,
    build_experiment_overview,
    build_task_summary,
)

def render_table(table):
    output = StringIO()
    console = Console(file=output, width=160, force_terminal=False)
    console.print(table)
    return output.getvalue()

def test_find_experiment_rejects_path_traversal(tmp_path):
    runs_dir = tmp_path / "runs"
    outside = tmp_path / "outside"
    outside.mkdir()

    (outside / "experiment.json").write_text(
        json.dumps({"task_id": "outside"}),
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        find_experiment(runs_dir, "../outside")


def test_find_experiment_rejects_directory_symlink_escape(tmp_path):
    runs_dir = tmp_path / "runs"
    experiments_dir = runs_dir / "experiments"
    outside = tmp_path / "outside"

    experiments_dir.mkdir(parents=True)
    outside.mkdir()

    (outside / "experiment.json").write_text(
        json.dumps({"task_id": "outside"}),
        encoding="utf-8",
    )

    try:
        (experiments_dir / "linked").symlink_to(
            outside,
            target_is_directory=True,
        )
    except (OSError, NotImplementedError):
        pytest.skip("Directory symlinks are not supported")

    with pytest.raises(ValueError):
        find_experiment(runs_dir, "linked")


def test_find_run_rejects_result_symlink_escape(tmp_path):
    runs_dir = tmp_path / "runs"
    run_dir = runs_dir / "run-1"
    run_dir.mkdir(parents=True)

    outside = tmp_path / "outside.json"
    outside.write_text(
        json.dumps({"run_id": "run-1"}),
        encoding="utf-8",
    )

    try:
        (run_dir / "result.json").symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("File symlinks are not supported")

    with pytest.raises(ValueError):
        find_run(runs_dir, "run-1")


@pytest.mark.parametrize("payload", [
    [],
    ["unexpected"],
    "unexpected",
    123,
    None,
])
def test_load_json_returns_dict_for_non_object_json(tmp_path, payload):
    path = tmp_path / "data.json"
    path.write_text(json.dumps(payload), encoding="utf-8")

    assert load_json(path) == {}


@pytest.mark.parametrize("agent_result", [
    [],
    "unexpected",
    123,
])
def test_build_agent_response_handles_malformed_agent_result(agent_result):
    result = build_agent_response({"agent_result": agent_result})
    assert isinstance(result, Text)


@pytest.mark.parametrize("tool_calls", [
    "unexpected",
    {"unexpected": "value"},
    [None, "invalid", 123],
])
def test_build_tool_calls_handles_malformed_data(tool_calls):
    result = build_tool_calls({
        "agent_result": {"tool_calls": tool_calls}
    })
    assert isinstance(result, (Text, Group))


def test_build_tool_calls_handles_non_dict_agent_result():
    result = build_tool_calls({"agent_result": ["invalid"]})
    assert isinstance(result, Text)


def test_build_prompt_rejects_symlink_escape(tmp_path):
    run_dir = tmp_path / "run"
    run_dir.mkdir()

    outside = tmp_path / "outside.txt"
    outside.write_text("secret external prompt", encoding="utf-8")

    try:
        (run_dir / "prompt.txt").symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("File symlinks are not supported")

    result = build_prompt(run_dir)

    assert isinstance(result, Text)
    assert "secret external prompt" not in result.plain

def test_display_experiment_rejects_external_result_file(
    tmp_path, capsys
):
    runs_dir = tmp_path / "runs"
    experiment_dir = runs_dir / "experiments" / "exp-1"
    experiment_dir.mkdir(parents=True)

    outside = tmp_path / "outside.json"
    outside.write_text(
        json.dumps({"run_id": "external", "agent_result": {}}),
        encoding="utf-8",
    )

    (experiment_dir / "experiment.json").write_text(
        json.dumps({
            "provider": "mock",
            "runs": [{
                "run_id": "run-1",
                "result_file": str(outside),
            }],
        }),
        encoding="utf-8",
    )

    (experiment_dir / "experiment_manifest.json").write_text(
        "{}",
        encoding="utf-8",
    )

    display_experiment_artifacts(runs_dir, "exp-1")
    output = capsys.readouterr().out

    assert "Could not load run run-1" in output
    assert "Run ID external" not in output

def test_display_experiment_rejects_manifest_symlink_escape(
    tmp_path, monkeypatch
):
    runs_dir = tmp_path / "runs"
    experiment_dir = runs_dir / "experiments" / "exp-1"
    experiment_dir.mkdir(parents=True)

    (experiment_dir / "experiment.json").write_text(
        json.dumps({"provider": "mock", "runs": []}),
        encoding="utf-8",
    )

    outside = tmp_path / "external-manifest.json"
    outside.write_text(
        json.dumps({"secret": "external data"}),
        encoding="utf-8",
    )

    (experiment_dir / "experiment_manifest.json").symlink_to(outside)

    original_load_json = load_json
    loaded_paths = []

    def tracking_load_json(path):
        loaded_paths.append(Path(path).resolve())
        return original_load_json(path)

    monkeypatch.setattr(
        "skilltest.artifact_report.load_json",
        tracking_load_json,
    )

    display_experiment_artifacts(runs_dir, "exp-1")

    assert outside.resolve() not in loaded_paths

def test_build_experiment_overview_for_suite():
    table = build_experiment_overview(
        {
            "experiment_id": "suite-1",
            "experiment_type": "suite",
            "tasks": [
                {"task_id": "hello"},
                {"task_id": "calculator"},
            ],
            "provider": "groq",
            "model": "test-model",
        },
        {"status": "completed"},
    )

    output = render_table(table)

    assert "Suite" in output
    assert "Task Count" in output
    assert "2" in output
    assert "hello" not in output


def test_build_task_summary_displays_condition_metrics():
    table = build_task_summary({
        "tasks": [
            {
                "task_id": "hello_world",
                "summary": {
                    "baseline": {
                        "scheduled_runs": 5,
                        "valid_observations": 4,
                        "invalid_observations": 1,
                        "observation_coverage": 0.8,
                        "valid_observation_pass_rate": 0.75,
                    },
                    "skill": {
                        "scheduled_runs": 5,
                        "valid_observations": 5,
                        "invalid_observations": 0,
                        "observation_coverage": 1.0,
                        "valid_observation_pass_rate": 0.8,
                    },
                    "control": {
                        "scheduled_runs": 5,
                        "valid_observations": 5,
                        "invalid_observations": 0,
                        "observation_coverage": 1.0,
                        "valid_observation_pass_rate": 0.6,
                    },
                },
            }
        ],
    })

    output = render_table(table)

    assert "hello_world" in output
    assert "Baseline" in output
    assert "Skill" in output
    assert "Control" in output
    assert "80.0%" in output
    assert "75.0%" in output


def test_build_task_summary_handles_malformed_data():
    table = build_task_summary({
        "tasks": [
            None,
            {"task_id": "bad", "summary": "invalid"},
            {"task_id": "empty", "summary": {}},
        ],
    })

    assert table is not None