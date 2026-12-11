
import threading
import time
from pathlib import Path

import pytest

from skilltest.task_loader import BenchmarkTask
from skilltest.orchestration.models import AgentConfig
from skilltest.orchestration import runner as orchestration_runner
from skilltest.orchestration.dashboard import AgentDashboard


def make_task(task_id="hello_world"):
    task_dir = Path("/tmp") / task_id

    return BenchmarkTask(
        id=task_id,
        description=f"Test task {task_id}",
        prompt="Complete this task",
        task_dir=task_dir,
        setup_dir=task_dir / "setup",
        tests_dir=task_dir / "tests",
        timeout_seconds=30,
    )


class FakeAdapter:
    def __init__(self, model, max_tool_calls=10):
        self.model = model
        self.max_tool_calls = max_tool_calls


def install_fake_adapters(monkeypatch):
    for provider in orchestration_runner.ADAPTERS:
        monkeypatch.setitem(
            orchestration_runner.ADAPTERS,
            provider,
            FakeAdapter,
        )


def test_run_agents_executes_all_agents(monkeypatch, tmp_path):
    install_fake_adapters(monkeypatch)

    calls = []

    def fake_run_task(task, adapter, provider, runs_dir):
        calls.append((task.id, adapter.model, provider))
        return {"success": True}

    monkeypatch.setattr(
        orchestration_runner,
        "run_task",
        fake_run_task,
    )

    task = make_task()

    configs = [
        AgentConfig("openai", "model-a", task),
        AgentConfig("claude", "model-b", task),
    ]

    result = orchestration_runner.run_agents(
        configs,
        mode="same_task",
        parallel=2,
        runs_dir=tmp_path,
    )

    assert len(result.agents) == 2
    assert all(agent.status == "completed" for agent in result.agents)
    assert len(calls) == 2
    assert {call[1] for call in calls} == {"model-a", "model-b"}


def test_run_agents_supports_different_tasks(monkeypatch, tmp_path):
    install_fake_adapters(monkeypatch)

    calls = []

    def fake_run_task(task, adapter, provider, runs_dir):
        calls.append(task.id)
        return {"success": True}

    monkeypatch.setattr(
        orchestration_runner,
        "run_task",
        fake_run_task,
    )

    configs = [
        AgentConfig("openai", "model-a", make_task("task_a")),
        AgentConfig("claude", "model-b", make_task("task_b")),
    ]

    result = orchestration_runner.run_agents(
        configs,
        mode="different_tasks",
        parallel=2,
        runs_dir=tmp_path,
    )

    assert len(result.agents) == 2
    assert all(agent.status == "completed" for agent in result.agents)
    assert set(calls) == {"task_a", "task_b"}


def test_agent_failure_does_not_stop_other_agents(
    monkeypatch,
    tmp_path,
):
    class SometimesFailingAdapter:
        def __init__(self, model, max_tool_calls=10):
            if model == "bad-model":
                raise RuntimeError("Adapter initialization failed")

            self.model = model

    monkeypatch.setitem(
        orchestration_runner.ADAPTERS,
        "openai",
        SometimesFailingAdapter,
    )

    monkeypatch.setattr(
        orchestration_runner,
        "run_task",
        lambda **kwargs: {"success": True},
    )

    task = make_task()

    configs = [
        AgentConfig("openai", "bad-model", task),
        AgentConfig("openai", "good-model", task),
    ]

    result = orchestration_runner.run_agents(
        configs,
        mode="same_task",
        parallel=2,
        runs_dir=tmp_path,
    )

    assert result.agents[0].status == "failed"
    assert "Adapter initialization failed" in result.agents[0].error

    assert result.agents[1].status == "completed"



def test_missing_api_key_is_sanitized_in_orchestration(
    monkeypatch,
    tmp_path,
):
    class MissingKeyAdapter:
        def __init__(self, model, max_tool_calls=10):
            raise RuntimeError(
                "OPENAI_API_KEY environment variable is not set"
            )

    monkeypatch.setitem(
        orchestration_runner.ADAPTERS,
        "openai",
        MissingKeyAdapter,
    )

    result = orchestration_runner.run_agents(
        [AgentConfig("openai", "test-model", make_task())],
        mode="same_task",
        parallel=1,
        runs_dir=tmp_path,
    )

    agent = result.agents[0]
    assert agent.status == "failed"
    assert agent.failure_category == "configuration_error"
    assert agent.error == (
        "The provider or adapter configuration is invalid."
    )
    assert "OPENAI_API_KEY" not in agent.error


def test_provider_limit_restricts_concurrency(
    monkeypatch,
    tmp_path,
):
    install_fake_adapters(monkeypatch)

    lock = threading.Lock()
    active = 0
    maximum_active = 0

    def fake_run_task(task, adapter, provider, runs_dir):
        nonlocal active, maximum_active

        with lock:
            active += 1
            maximum_active = max(maximum_active, active)

        time.sleep(0.05)

        with lock:
            active -= 1

        return {"success": True}

    monkeypatch.setattr(
        orchestration_runner,
        "run_task",
        fake_run_task,
    )

    task = make_task()

    configs = [
        AgentConfig("openai", f"model-{index}", task)
        for index in range(4)
    ]

    orchestration_runner.run_agents(
        configs,
        mode="same_task",
        parallel=4,
        runs_dir=tmp_path,
        provider_limits={"openai": 1},
    )

    assert maximum_active == 1


def test_same_task_mode_rejects_different_tasks():
    configs = [
        AgentConfig("openai", "model-a", make_task("task_a")),
        AgentConfig("claude", "model-b", make_task("task_b")),
    ]

    with pytest.raises(ValueError, match="same task"):
        orchestration_runner.run_agents(
            configs,
            mode="same_task",
        )


def test_different_tasks_mode_rejects_duplicate_tasks():
    task = make_task()

    configs = [
        AgentConfig("openai", "model-a", task),
        AgentConfig("claude", "model-b", task),
    ]

    with pytest.raises(ValueError, match="different task"):
        orchestration_runner.run_agents(
            configs,
            mode="different_tasks",
        )


def test_run_agents_rejects_invalid_parallelism():
    with pytest.raises(ValueError, match="parallel"):
        orchestration_runner.run_agents(
            [AgentConfig("openai", "model-a", make_task())],
            mode="same_task",
            parallel=0,
        )


def test_run_agents_rejects_unsupported_provider():
    with pytest.raises(ValueError, match="Unsupported provider"):
        orchestration_runner.run_agents(
            [AgentConfig("unknown", "model-a", make_task())],
            mode="same_task",
        )

def test_run_agents_sends_live_status_updates(monkeypatch, tmp_path):
    install_fake_adapters(monkeypatch)

    statuses = []
    lock = threading.Lock()

    def track_update(result):
        with lock:
            statuses.append(
                [agent.status for agent in result.agents]
            )

    def fake_run_task(task, adapter, provider, runs_dir):
        time.sleep(0.05)
        return {"success": True}

    monkeypatch.setattr(
        orchestration_runner,
        "run_task",
        fake_run_task,
    )

    task = make_task()

    configs = [
        AgentConfig("openai", "model-a", task),
        AgentConfig("claude", "model-b", task),
    ]

    result = orchestration_runner.run_agents(
        configs,
        mode="same_task",
        parallel=2,
        runs_dir=tmp_path,
        on_update=track_update,
    )

    assert statuses[0] == ["queued", "queued"]

    assert any("running" in state for state in statuses)

    assert statuses[-1] == ["completed", "completed"]

    assert all(
        agent.status == "completed"
        for agent in result.agents
    )

def test_agents_execute_concurrently(monkeypatch, tmp_path):
    install_fake_adapters(monkeypatch)

    lock = threading.Lock()
    active = 0
    maximum_active = 0

    def fake_run_task(task, adapter, provider, runs_dir):
        nonlocal active, maximum_active

        with lock:
            active += 1
            maximum_active = max(maximum_active, active)

        time.sleep(0.15)

        with lock:
            active -= 1

        return {"success": True}

    monkeypatch.setattr(
        orchestration_runner,
        "run_task",
        fake_run_task,
    )

    task = make_task()

    configs = [
        AgentConfig("openai", f"model-{i}", task)
        for i in range(3)
    ]

    result = orchestration_runner.run_agents(
        configs,
        mode="same_task",
        parallel=3,
        runs_dir=tmp_path,
    )

    assert maximum_active >= 2
    assert all(agent.status == "completed" for agent in result.agents)    