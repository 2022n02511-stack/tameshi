
from pathlib import Path
from unittest.mock import MagicMock

from rich.console import Console
from time import monotonic

from skilltest.orchestration.dashboard import AgentDashboard
from skilltest.orchestration.models import (
    AgentConfig,
    AgentExecution,
    OrchestrationResult,
)
from types import SimpleNamespace
from unittest.mock import patch

from skilltest.orchestration.cli import run_agents_with_dashboard
from skilltest.orchestration.models import (
    AgentConfig,
    AgentExecution,
    OrchestrationResult,
)

def test_dashboard_renders_queued_agent():
    task = MagicMock()
    task.id = "hello_world"

    agent = AgentExecution(
        agent_id="agent-1",
        config=AgentConfig(
            provider="openai",
            model="test-model",
            task=task,
        ),
    )

    result = OrchestrationResult(
        orchestration_id="test-run",
        mode="same_task",
        agents=[agent],
        results_dir=Path("runs"),
    )

    dashboard = AgentDashboard(
        console=Console(record=True, width=200)
    )

    dashboard(result)

    dashboard.console.print(dashboard)
    

    rendered = dashboard.console.export_text()

    assert "openai" in rendered
    assert "hello_world" in rendered
    assert "queued" in rendered


def test_dashboard_renders_failed_agent():
    task = MagicMock()
    task.id = "hello_world"

    agent = AgentExecution(
        agent_id="agent-1",
        config=AgentConfig(
            provider="groq",
            model="test-model",
            task=task,
        ),
        status="failed",
        error="RuntimeError: test failure",
    )

    result = OrchestrationResult(
        orchestration_id="test-run",
        mode="same_task",
        agents=[agent],
    )

    dashboard = AgentDashboard(
        console=Console(record=True, width=200)
    )

    dashboard(result)
    dashboard.console.print(dashboard)

    rendered = dashboard.console.export_text()

    assert "ORCH ERROR" in rendered
    assert "RuntimeError: test failure" in rendered


def test_dashboard_renders_completed_agent():
    task = MagicMock()
    task.id = "hello_world"

    run_result = MagicMock()
    run_result.agent_success = True
    run_result.evaluation_skipped = False
    run_result.evaluation_passed = True

    agent = AgentExecution(
        agent_id="agent-1",
        config=AgentConfig(
            provider="gemini",
            model="test-model",
            task=task,
        ),
        status="completed",
        result=run_result,
    )

    result = OrchestrationResult(
        orchestration_id="test-run",
        mode="same_task",
        agents=[agent],
    )

    dashboard = AgentDashboard(
        console=Console(record=True, width=200)
    )

    dashboard(result)
    dashboard.console.print(dashboard)

    rendered = dashboard.console.export_text()

    assert "PASSED" in rendered

def test_dashboard_receives_live_agent_updates():
    task = SimpleNamespace(id="hello_world")

    config = AgentConfig(
        provider="openai",
        model="test-model",
        task=task,
    )

    execution = AgentExecution(
        agent_id="agent-1",
        config=config,
    )

    result = OrchestrationResult(
        orchestration_id="test-run",
        mode="same_task",
        agents=[execution],
    )

    received_statuses = []

    class TrackingDashboard(AgentDashboard):
        def __call__(self, result):
            super().__call__(result)
            received_statuses.append(
                [agent.status for agent in result.agents]
            )

    dashboard = TrackingDashboard()

    with patch(
        "skilltest.orchestration.cli.AgentDashboard",
        return_value=dashboard,
    ):
        with patch(
            "skilltest.orchestration.cli.run_agents"
        ) as mock_run:

            def fake_run(configs, **kwargs):
                kwargs["on_update"](result)

                execution.status = "running"
                execution.started_at = monotonic()
                kwargs["on_update"](result)

                execution.status = "completed"
                execution.finished_at = monotonic()
                kwargs["on_update"](result)

                return result

            mock_run.side_effect = fake_run

            returned = run_agents_with_dashboard(
                [config],
                mode="same_task",
            )

    assert returned is result
    assert received_statuses == [
        ["queued"],
        ["running"],
        ["completed"],
    ]