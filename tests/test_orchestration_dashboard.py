
from pathlib import Path
from unittest.mock import MagicMock

from rich.console import Console

from skilltest.orchestration.dashboard import AgentDashboard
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
