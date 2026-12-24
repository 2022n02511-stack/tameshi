import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from skilltest.adapters.base import AgentResult
from skilltest.runner import run_task
from skilltest.task_loader import BenchmarkTask


@pytest.fixture
def task(tmp_path):
    task_dir = tmp_path / "task"
    setup_dir = task_dir / "setup"
    tests_dir = task_dir / "tests"

    setup_dir.mkdir(parents=True)
    tests_dir.mkdir()

    (setup_dir / "solution.py").write_text("pass\n")

    return BenchmarkTask(
        id="test_task",
        description="Test task",
        prompt="Complete the task",
        task_dir=task_dir,
        setup_dir=setup_dir,
        tests_dir=tests_dir,
        timeout_seconds=10,
    )


class FakeAdapter:
    model = "test-model"

    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error

    def run(self, agent_task):
        if self.error:
            raise self.error
        return self.result


def successful_agent():
    return AgentResult(
        response="Completed",
        success=True,
        input_tokens=10,
        output_tokens=5,
        total_tokens=15,
    )


def failed_agent(category):
    return AgentResult(
        response="",
        success=False,
        error="Agent failed",
        failure_category=category,
        input_tokens=10,
        output_tokens=5,
        total_tokens=15,
    )


def execute(task, tmp_path, monkeypatch, adapter, repetition=None):
    monkeypatch.setattr(
        "skilltest.runner.run_evaluator",
        lambda task, workspace: (True, "1 passed", None),
    )

    return run_task(
        task=task,
        adapter=adapter,
        provider="mock",
        runs_dir=tmp_path / "runs",
        repetition=repetition,
    )


@pytest.mark.parametrize(
    "category",
    ["timeout", "rate_limit", "connection_error", "server_error"],
)
def test_infrastructure_failures_are_invalid_but_nonfatal(
    task, tmp_path, monkeypatch, category
):
    result = execute(
        task, tmp_path, monkeypatch,
        FakeAdapter(result=failed_agent(category)),
    )

    assert result.observation_valid is False
    assert result.fatal_error is False
    assert result.failure_stage == "agent"

    record = json.loads(result.result_file.read_text())
    assert record["observation_valid"] is False
    assert record["fatal_error"] is False
    assert record["failure_category"] == category


@pytest.mark.parametrize(
    "category",
    [
        "authentication_error",
        "configuration_error",
        "provider_api_error",
    ],
)
def test_fatal_provider_failures(
    task, tmp_path, monkeypatch, category
):
    result = execute(
        task, tmp_path, monkeypatch,
        FakeAdapter(result=failed_agent(category)),
    )

    assert result.observation_valid is False
    assert result.fatal_error is True


@pytest.mark.parametrize(
    "category",
    [
        "invalid_tool_name",
        "malformed_tool_call",
        "tool_execution_error",
        "empty_response",
        "agent_error",
    ],
)
def test_agent_failures_are_valid_task_failures(
    task, tmp_path, monkeypatch, category
):
    result = execute(
        task, tmp_path, monkeypatch,
        FakeAdapter(result=failed_agent(category)),
    )

    assert result.observation_valid is True
    assert result.fatal_error is False
    assert result.failure_stage == "agent"


def test_evaluator_timeout_is_valid_task_failure(
    task, tmp_path, monkeypatch
):
    monkeypatch.setattr(
        "skilltest.runner.run_evaluator",
        lambda task, workspace: (
            False, "Timed out", "Evaluator timed out after 10 seconds"
        ),
    )

    result = run_task(
        task, FakeAdapter(result=successful_agent()),
        "mock", tmp_path / "runs",
    )

    assert result.observation_valid is True
    assert result.evaluation_failure_category == "evaluation_timeout"
    assert result.failure_stage == "evaluator"


def test_evaluator_launch_failure_is_invalid_observation(
    task, tmp_path, monkeypatch
):
    monkeypatch.setattr(
        "skilltest.runner.run_evaluator",
        lambda task, workspace: (
            False, "",
            "Could not execute evaluator: FileNotFoundError: pytest",
        ),
    )

    result = run_task(
        task, FakeAdapter(result=successful_agent()),
        "mock", tmp_path / "runs",
    )

    assert result.observation_valid is False
    assert result.evaluation_failure_category == "evaluator_infrastructure_error"


def test_successful_run_is_valid_observation(
    task, tmp_path, monkeypatch
):
    result = execute(
        task, tmp_path, monkeypatch,
        FakeAdapter(result=successful_agent()),
    )

    assert result.observation_valid is True
    assert result.fatal_error is False
    assert result.agent_success is True
    assert result.evaluation_passed is True

    record = json.loads(result.result_file.read_text())
    assert record["observation_valid"] is True
    assert record["end_to_end_success"] is True


def test_unexpected_adapter_exception_uses_common_classifier(
    task, tmp_path, monkeypatch
):
    result = execute(
        task, tmp_path, monkeypatch,
        FakeAdapter(error=RuntimeError("unexpected failure")),
    )

    assert result.agent_result.failure_category == "agent_error"
    assert result.observation_valid is True
    assert result.fatal_error is False

def test_repetition_is_stored_in_result_and_result_json(
    task, tmp_path, monkeypatch
):
    result = execute(
        task,
        tmp_path,
        monkeypatch,
        FakeAdapter(result=successful_agent()),
        repetition=3,
    )

    record = json.loads(result.result_file.read_text())

    assert result.repetition == 3
    assert record["repetition"] == 3