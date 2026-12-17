
from io import StringIO

from rich.console import Console

from skilltest.orchestration.analysis_report_dashboard import (
    display_analysis_report,
)


def make_report():
    return {
        "schema_version": 1,
        "report_type": "analysis",
        "run_id": "analysis-123",
        "status": "partial",
        "started_at": "2026-12-07T20:00:00+00:00",
        "generated_at": "2026-12-07T20:00:12+00:00",
        "total_agents": 2,
        "completed": 1,
        "failed": 1,
        "success_rate": 50,
        "total_duration_seconds": 12,
        "input_tokens": 100,
        "output_tokens": 50,
        "total_tokens": 150,
        "agents": [
            {
                "agent_id": "reviewer",
                "provider": "groq",
                "model": "test-model",
                "status": "completed",
                "duration_seconds": 5,
                "input_tokens": 60,
                "output_tokens": 40,
                "total_tokens": 100,
                "error": None,
            },
            {
                "agent_id": "test-review",
                "provider": "groq",
                "model": "test-model",
                "status": "failed",
                "duration_seconds": 7,
                "input_tokens": 40,
                "output_tokens": 10,
                "total_tokens": 50,
                "error": "Provider unavailable",
            },
        ],
    }


def render(report):
    output = StringIO()
    console = Console(
        file=output,
        width=180,
        force_terminal=True,
        color_system=None,
    )

    returned = display_analysis_report(report, console=console)

    return returned, output.getvalue()


def test_dashboard_displays_summary_and_agents():
    report = make_report()

    returned, rendered = render(report)

    assert returned is report
    assert "TAMESHI ANALYSIS REPORT" in rendered
    assert "analysis-123" in rendered
    assert "PARTIAL" in rendered
    assert "Execution success rate" in rendered
    assert "reviewer" in rendered
    assert "test-review" in rendered
    assert "COMPLETED" in rendered
    assert "FAILED" in rendered
    assert "Provider unavailable" in rendered


def test_dashboard_handles_empty_report():
    report = {
        "run_id": "empty-analysis",
        "status": "failed",
        "total_agents": 0,
        "completed": 0,
        "failed": 0,
        "agents": [],
    }

    _, rendered = render(report)

    assert "empty-analysis" in rendered
    assert "Agent results" in rendered
    assert "No agents recorded" in rendered


def test_dashboard_handles_unknown_token_usage():
    report = make_report()

    for agent in report["agents"]:
        agent["input_tokens"] = None
        agent["output_tokens"] = None
        agent["total_tokens"] = None

    _, rendered = render(report)

    assert "Total tokens" in rendered
    assert "Agent results" in rendered
