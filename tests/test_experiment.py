
import json
import random
from pathlib import Path
from types import SimpleNamespace

import pytest
from skilltest.exceptions import ExperimentFailedError
from skilltest.experiment import (
    CONDITIONS,
    run_experiment,
    summarize_results,
)
import threading
import time

def make_result(
    condition,
    run_id,
    agent_success=True,
    evaluation_passed=True,
    total_tokens=100,
    observation_valid=True,
    failure_category=None,
    evaluation_failure_category=None,
    fatal_error=False,
):
    return SimpleNamespace(
        condition=condition,
        run_id=run_id,
        agent_success=agent_success,
        evaluation_passed=evaluation_passed,
        observation_valid=observation_valid,
        evaluation_failure_category=evaluation_failure_category,
        fatal_error=fatal_error,
        agent_result=SimpleNamespace(
            total_tokens=total_tokens,
            failure_category=failure_category,
        ),
        result_file=Path(f"runs/{run_id}/result.json"),
    )


def test_summarize_results():
    results = [
        make_result("baseline", "1", total_tokens=100),
        make_result("baseline", "2", total_tokens=200),
        make_result(
            "baseline",
            "3",
            agent_success=False,
            evaluation_passed=None,
            total_tokens=None,
        ),
        make_result(
            "skill",
            "4",
            evaluation_passed=False,
            total_tokens=150,
        ),
        make_result("control", "5", total_tokens=50),
    ]

    summary = summarize_results(results)

    assert summary["baseline"]["total_runs"] == 3
    assert summary["baseline"]["passed_runs"] == 2
    assert summary["baseline"]["failed_runs"] == 1
    assert summary["baseline"]["pass_rate"] == pytest.approx(2 / 3)
    assert summary["baseline"]["total_tokens"] == 300
    assert summary["baseline"]["average_tokens"] == 150

    assert summary["skill"]["passed_runs"] == 0
    assert summary["skill"]["pass_rate"] == 0

    assert summary["control"]["passed_runs"] == 1
    assert summary["control"]["pass_rate"] == 1


def test_summarize_results_handles_missing_tokens():
    results = [
        make_result("baseline", "1", total_tokens=None),
    ]

    summary = summarize_results(results)

    assert summary["baseline"]["total_tokens"] == 0
    assert summary["baseline"]["average_tokens"] is None


def test_run_experiment_executes_all_conditions(
    tmp_path,
    monkeypatch,
):
    skill_file = tmp_path / "SKILL.md"
    control_file = tmp_path / "reference.md"

    skill_file.write_text("# Skill")
    control_file.write_text("# Control")

    task = SimpleNamespace(id="hello_world")
    adapter = SimpleNamespace(model="mock-model")

    calls = []

    def fake_run_task(**kwargs):
        calls.append(kwargs)

        return make_result(
            condition=kwargs["condition"],
            run_id=f"run-{len(calls)}",
        )

    monkeypatch.setattr(
        "skilltest.experiment.run_task",
        fake_run_task,
    )

    record = run_experiment(
        task=task,
        adapter=adapter,
        provider="mock",
        skill_file=skill_file,
        control_file=control_file,
        repetitions=2,
        runs_dir=tmp_path / "runs",
        seed=42,
    )

    assert len(calls) == 6
    assert len(record["execution_order"]) == 6

    for condition in CONDITIONS:
        assert sum(
            call["condition"] == condition
            for call in calls
        ) == 2

    assert record["task_id"] == "hello_world"
    assert record["provider"] == "mock"
    assert record["model"] == "mock-model"
    assert record["repetitions"] == 2

    assert all(
        call["context_file"] is None
        for call in calls
        if call["condition"] == "baseline"
    )

    assert all(
        call["context_file"] == skill_file.resolve()
        for call in calls
        if call["condition"] == "skill"
    )

    assert all(
        call["context_file"] == control_file.resolve()
        for call in calls
        if call["condition"] == "control"
    )

    experiment_file = (
        Path(record["runs"][0]["result_file"]).parents[2]
        / "experiment.json"
    )

    # The record should exist in the experiment directory.
    experiment_files = list(
        (tmp_path / "runs" / "experiments").glob(
            "*/experiment.json"
        )
    )

    assert len(experiment_files) == 1

    saved_record = json.loads(
        experiment_files[0].read_text()
    )

    assert saved_record["experiment_id"] == record["experiment_id"]
    assert len(saved_record["runs"]) == 6


def test_run_experiment_uses_seeded_condition_order(
    tmp_path,
    monkeypatch,
):
    skill_file = tmp_path / "SKILL.md"
    control_file = tmp_path / "reference.md"

    skill_file.write_text("# Skill")
    control_file.write_text("# Control")

    calls = []

    def fake_run_task(**kwargs):
        calls.append(kwargs["condition"])
        return make_result(
            kwargs["condition"],
            f"run-{len(calls)}",
        )

    monkeypatch.setattr(
        "skilltest.experiment.run_task",
        fake_run_task,
    )

    run_experiment(
        task=SimpleNamespace(id="hello_world"),
        adapter=SimpleNamespace(model="mock-model"),
        provider="mock",
        skill_file=skill_file,
        control_file=control_file,
        repetitions=3,
        runs_dir=tmp_path / "runs",
        seed=42,
    )

    rng = random.Random(42)
    expected = []

    for _ in range(3):
        conditions = list(CONDITIONS)
        rng.shuffle(conditions)
        expected.extend(conditions)

    assert calls == expected


def test_run_experiment_rejects_invalid_repetitions(tmp_path):
    skill_file = tmp_path / "SKILL.md"
    control_file = tmp_path / "reference.md"

    skill_file.write_text("# Skill")
    control_file.write_text("# Control")

    with pytest.raises(ValueError):
        run_experiment(
            task=SimpleNamespace(id="hello_world"),
            adapter=SimpleNamespace(model="mock-model"),
            provider="mock",
            skill_file=skill_file,
            control_file=control_file,
            repetitions=0,
            runs_dir=tmp_path / "runs",
        )


def test_run_experiment_rejects_missing_skill_file(tmp_path):
    control_file = tmp_path / "reference.md"
    control_file.write_text("# Control")

    with pytest.raises(FileNotFoundError):
        run_experiment(
            task=SimpleNamespace(id="hello_world"),
            adapter=SimpleNamespace(model="mock-model"),
            provider="mock",
            skill_file=tmp_path / "missing.md",
            control_file=control_file,
            runs_dir=tmp_path / "runs",
        )


def test_run_experiment_respects_provider_concurrency_limit(
    tmp_path,
    monkeypatch,
):
    skill_file = tmp_path / "SKILL.md"
    control_file = tmp_path / "reference.md"

    skill_file.write_text("# Skill")
    control_file.write_text("# Control")

    lock = threading.Lock()
    active = 0
    max_active = 0
    completed = 0

    def fake_run_task(**kwargs):
        nonlocal active, max_active, completed

        with lock:
            active += 1
            max_active = max(max_active, active)

        try:
            time.sleep(0.05)

            with lock:
                completed += 1
                run_id = f"run-{completed}"

            return make_result(
                condition=kwargs["condition"],
                run_id=run_id,
            )
        finally:
            with lock:
                active -= 1

    monkeypatch.setattr(
        "skilltest.experiment.run_task",
        fake_run_task,
    )

    record = run_experiment(
        task=SimpleNamespace(id="hello_world"),
        adapter=SimpleNamespace(model="mock-model"),
        provider="mock",
        skill_file=skill_file,
        control_file=control_file,
        repetitions=5,
        parallel=10,
        provider_limits={"mock": 2},
        runs_dir=tmp_path / "runs",
        seed=42,
    )

    assert completed == 15
    assert len(record["runs"]) == 15
    assert max_active == 2

from skilltest.experiment import run_suite_experiment


def test_run_suite_experiment_executes_all_tasks_and_conditions(
    tmp_path,
    monkeypatch,
):
    skill_file = tmp_path / "SKILL.md"
    control_file = tmp_path / "control.md"
    skill_file.write_text("# Skill")
    control_file.write_text("# Control")

    tasks = [
        SimpleNamespace(
            task=SimpleNamespace(id="alpha"),
            sha256="a" * 64,
        ),
        SimpleNamespace(
            task=SimpleNamespace(id="beta"),
            sha256="b" * 64,
        ),
    ]

    calls = []

    def fake_run_task(**kwargs):
        calls.append(kwargs)
        return make_result(
            kwargs["condition"],
            f"run-{len(calls)}",
        )

    monkeypatch.setattr(
        "skilltest.experiment.run_task",
        fake_run_task,
    )

    record = run_suite_experiment(
        tasks=tasks,
        adapter=SimpleNamespace(model="mock-model"),
        provider="mock",
        skill_file=skill_file,
        control_file=control_file,
        repetitions=2,
        runs_dir=tmp_path / "runs",
        seed=42,
    )

    assert len(calls) == 12
    assert len(record["runs"]) == 12
    assert record["experiment_type"] == "suite"
    assert record["status"] == "completed"

    assert {run["task_id"] for run in record["runs"]} == {
        "alpha",
        "beta",
    }

    assert len(record["tasks"]) == 2

    for task_record in record["tasks"]:
        assert task_record["summary"]["baseline"]["total_runs"] == 2
        assert task_record["summary"]["skill"]["total_runs"] == 2
        assert task_record["summary"]["control"]["total_runs"] == 2

    for condition in CONDITIONS:
        assert sum(
            call["condition"] == condition
            for call in calls
        ) == 4


def test_run_suite_experiment_aggregates_results_across_tasks(
    tmp_path,
    monkeypatch,
):
    skill_file = tmp_path / "SKILL.md"
    control_file = tmp_path / "control.md"
    skill_file.write_text("# Skill")
    control_file.write_text("# Control")

    tasks = [
        SimpleNamespace(
            task=SimpleNamespace(id="alpha"),
            sha256="a" * 64,
        ),
        SimpleNamespace(
            task=SimpleNamespace(id="beta"),
            sha256="b" * 64,
        ),
    ]

    def fake_run_task(**kwargs):
        passed = kwargs["task"].id == "alpha"

        return make_result(
            kwargs["condition"],
            f"{kwargs['task'].id}-{kwargs['condition']}",
            evaluation_passed=passed,
        )

    monkeypatch.setattr(
        "skilltest.experiment.run_task",
        fake_run_task,
    )

    record = run_suite_experiment(
        tasks=tasks,
        adapter=SimpleNamespace(model="mock-model"),
        provider="mock",
        skill_file=skill_file,
        control_file=control_file,
        repetitions=1,
        runs_dir=tmp_path / "runs",
    )

    assert record["tasks"][0]["summary"]["baseline"]["pass_rate"] == 1
    assert record["tasks"][1]["summary"]["baseline"]["pass_rate"] == 0

    assert record["summary"]["baseline"]["total_runs"] == 2
    assert record["summary"]["baseline"]["passed_runs"] == 1
    assert record["summary"]["baseline"]["pass_rate"] == 0.5


def test_run_suite_experiment_rejects_max_runs_exceeded(tmp_path):
    skill_file = tmp_path / "SKILL.md"
    control_file = tmp_path / "control.md"
    skill_file.write_text("# Skill")
    control_file.write_text("# Control")

    tasks = [
        SimpleNamespace(
            task=SimpleNamespace(id="alpha"),
            sha256="a" * 64,
        ),
        SimpleNamespace(
            task=SimpleNamespace(id="beta"),
            sha256="b" * 64,
        ),
    ]

    with pytest.raises(ValueError, match="max_runs"):
        run_suite_experiment(
            tasks=tasks,
            adapter=SimpleNamespace(model="mock-model"),
            provider="mock",
            skill_file=skill_file,
            control_file=control_file,
            repetitions=2,
            max_runs=11,
            runs_dir=tmp_path / "runs",
        )


def test_run_suite_experiment_records_worker_exceptions(
    tmp_path,
    monkeypatch,
):
    skill_file = tmp_path / "SKILL.md"
    control_file = tmp_path / "control.md"
    skill_file.write_text("# Skill")
    control_file.write_text("# Control")

    tasks = [
        SimpleNamespace(
            task=SimpleNamespace(id="alpha"),
            sha256="a" * 64,
        ),
    ]

    def fake_run_task(**kwargs):
        if kwargs["condition"] == "baseline":
            raise RuntimeError("simulated infrastructure error")

        return make_result(
            kwargs["condition"],
            f"run-{kwargs['condition']}",
        )

    monkeypatch.setattr(
        "skilltest.experiment.run_task",
        fake_run_task,
    )

    with pytest.raises(RuntimeError, match="unexpected worker error"):
        run_suite_experiment(
            tasks=tasks,
            adapter=SimpleNamespace(model="mock-model"),
            provider="mock",
            skill_file=skill_file,
            control_file=control_file,
            repetitions=1,
            runs_dir=tmp_path / "runs",
        )

    experiment_files = list(
        (tmp_path / "runs" / "experiments").glob("*/experiment.json")
    )

    assert len(experiment_files) == 1

    saved = json.loads(experiment_files[0].read_text())

    assert saved["status"] == "failed"
    assert len(saved["infrastructure_errors"]) == 1
    assert saved["infrastructure_errors"][0]["task_id"] == "alpha"
    assert len(saved["runs"]) == 2

    baseline = saved["summary"]["baseline"]

    assert baseline["scheduled_runs"] == 1
    assert baseline["valid_observations"] == 0
    assert baseline["invalid_observations"] == 1
    assert baseline["observation_coverage"] == 0
    assert baseline["invalid_observation_categories"][
        "unexpected_runner_exception"
    ] == 1


def test_summarize_results_excludes_invalid_observations():
    results = [
        make_result(
            "baseline",
            "1",
            agent_success=False,
            evaluation_passed=False,
        ),
        make_result(
            "baseline",
            "2",
            observation_valid=False,
            failure_category="rate_limit",
        ),
    ]

    summary = summarize_results(results, scheduled_runs=3)
    baseline = summary["baseline"]

    assert baseline["total_runs"] == 2
    assert baseline["scheduled_runs"] == 3
    assert baseline["valid_observations"] == 1
    assert baseline["invalid_observations"] == 2
    assert baseline["observation_coverage"] == pytest.approx(1 / 3)
    assert baseline["valid_observation_pass_rate"] == 0
    assert baseline["invalid_observation_categories"] == {
        "rate_limit": 1
    }


def test_summarize_results_tracks_evaluator_failure_categories():
    results = [
        make_result(
            "baseline",
            "1",
            agent_success=True,
            evaluation_passed=False,
            evaluation_failure_category="evaluation_timeout",
        ),
        make_result(
            "baseline",
            "2",
            agent_success=True,
            evaluation_passed=False,
            observation_valid=False,
            evaluation_failure_category="evaluator_infrastructure_error",
        ),
    ]

    summary = summarize_results(results, scheduled_runs=2)
    baseline = summary["baseline"]

    assert baseline["evaluation_failure_categories"] == {
        "evaluation_timeout": 1,
        "evaluator_infrastructure_error": 1,
    }
    assert baseline["valid_observations"] == 1
    assert baseline["invalid_observations"] == 1

def test_transient_infrastructure_failure_does_not_fail_experiment(
    tmp_path,
    monkeypatch,
):
    skill_file = tmp_path / "SKILL.md"
    control_file = tmp_path / "control.md"
    skill_file.write_text("# Skill")
    control_file.write_text("# Control")

    def fake_run_task(**kwargs):
        condition = kwargs["condition"]

        if condition == "baseline":
            return make_result(
                condition,
                "rate-limited",
                agent_success=False,
                evaluation_passed=None,
                observation_valid=False,
                failure_category="rate_limit",
            )

        return make_result(condition, condition)

    monkeypatch.setattr(
        "skilltest.experiment.run_task",
        fake_run_task,
    )

    record = run_experiment(
        task=SimpleNamespace(id="hello_world"),
        adapter=SimpleNamespace(model="mock-model"),
        provider="mock",
        skill_file=skill_file,
        control_file=control_file,
        repetitions=1,
        runs_dir=tmp_path / "runs",
    )

    assert record["status"] == "completed"
    assert record["summary"]["baseline"]["valid_observations"] == 0
    assert record["summary"]["baseline"]["invalid_observations"] == 1
    assert record["summary"]["baseline"]["observation_coverage"] == 0
    assert record["summary"]["baseline"]["invalid_observation_categories"] == {
        "rate_limit": 1
    }


def test_fatal_provider_error_fails_experiment(
    tmp_path,
    monkeypatch,
):
    skill_file = tmp_path / "SKILL.md"
    control_file = tmp_path / "control.md"
    skill_file.write_text("# Skill")
    control_file.write_text("# Control")

    def fake_run_task(**kwargs):
        condition = kwargs["condition"]

        if condition == "baseline":
            return make_result(
                condition,
                "fatal",
                agent_success=False,
                evaluation_passed=None,
                observation_valid=False,
                failure_category="authentication_error",
                fatal_error=True,
            )

        return make_result(condition, condition)

    monkeypatch.setattr(
        "skilltest.experiment.run_task",
        fake_run_task,
    )

    with pytest.raises(ExperimentFailedError, match="fatal"):
        run_experiment(
            task=SimpleNamespace(id="hello_world"),
            adapter=SimpleNamespace(model="mock-model"),
            provider="mock",
            skill_file=skill_file,
            control_file=control_file,
            repetitions=1,
            runs_dir=tmp_path / "runs",
        )

    experiment_files = list(
        (tmp_path / "runs" / "experiments").glob("*/experiment.json")
    )
    assert len(experiment_files) == 1

    record = json.loads(experiment_files[0].read_text())

    assert record["status"] == "failed"
    assert len(record["fatal_errors"]) == 1
    assert record["fatal_errors"][0]["failure_category"] == (
        "authentication_error"
    )