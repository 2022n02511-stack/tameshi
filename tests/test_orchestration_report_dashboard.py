from io import StringIO

from rich.console import Console

from skilltest.orchestration.report_dashboard import (
    display_orchestration_report,
)


def test_dashboard_displays_summary_and_agent_results():
    report = {
        "orchestration_id": "orch-123",
        "mode": "same_task",
        "summary": {
            "total_agents": 2,
            "completed": 1,
            "failed": 1,
            "success_rate": 50,
            "total_duration_seconds": 12.5,
            "input_tokens": 100,
            "output_tokens": 50,
            "total_tokens": 150,
        },
        "agents": [
            {
                "agent_id": "agent-1",
                "provider": "groq",
                "model": "model-a",
                "task_id": "hello_world",
                "status": "completed",
                "duration_seconds": 5.0,
                "tokens": {"total": 150},
            },
            {
                "agent_id": "agent-2",
                "provider": "openai",
                "model": "model-b",
                "task_id": "hello_world",
                "status": "failed",
                "error": "Provider unavailable",
                "duration_seconds": 7.5,
                "tokens": {"total": None},
            },
        ],
    }

    output = StringIO()
    console = Console(
        file=output,
        width=180,
        force_terminal=True,
        color_system=None,
    )
    returned = display_orchestration_report(report, console=console)
    rendered = output.getvalue()

    assert returned is report
    assert "TAMESHI ORCHESTRATION REPORT" in rendered
    assert "orch-123" in rendered
    assert "Total agents" in rendered
    assert "Execution success rate" in rendered
    assert "agent-1" in rendered
    assert "agent-2" in rendered
    assert "COMPLETED" in rendered
    assert "FAILED" in rendered
    assert "Provider unavailable" in rendered


def test_dashboard_handles_empty_report():
    report = {
        "orchestration_id": "empty-run",
        "mode": "different_tasks",
        "summary": {},
        "agents": [],
    }

    output = StringIO()
    console = Console(file=output, force_terminal=True, color_system=None)

    display_orchestration_report(report, console=console)

    rendered = output.getvalue()

    assert "empty-run" in rendered
    assert "Total agents" in rendered
    assert "Agent results" in rendered