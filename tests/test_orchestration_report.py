
import json
from pathlib import Path
from types import SimpleNamespace

from skilltest.orchestration.models import (
    AgentConfig,
    AgentExecution,
    OrchestrationResult,
)
from skilltest.orchestration.report import (
    build_orchestration_report,
    save_orchestration_report,
)


def make_execution(
    agent_id,
    status,
    *,
    result=None,
    error=None,
    started_at=None,
    finished_at=None,
    failure_category=None,
):
    return AgentExecution(
        agent_id=agent_id,
        config=AgentConfig(
            provider="groq",
            model="test-model",
            task=SimpleNamespace(id=f"task-{agent_id}"),
        ),
        status=status,
        result=result,
        error=error,
        failure_category=failure_category,
        started_at=started_at,
        finished_at=finished_at,
    )


def test_build_report_includes_completed_and_failed_agents(tmp_path):
    completed = make_execution(
        "agent-1",
        "completed",
        result={
            "run_id": "benchmark-1",
            "agent_result": {
                "input_tokens": 100,
                "output_tokens": 50,
                "total_tokens": 150,
            },
        },
        started_at=10.0,
        finished_at=15.0,
    )

    failed = make_execution(
        "agent-2",
        "failed",
        error="RuntimeError: provider unavailable",
        started_at=11.0,
        finished_at=13.0,
    )

    result = OrchestrationResult(
        orchestration_id="orch-1",
        mode="same_task",
        agents=[completed, failed],
        results_dir=tmp_path,
    )

    report = build_orchestration_report(result)

    assert report["report_type"] == "orchestration"
    assert report["orchestration_id"] == "orch-1"

    summary = report["summary"]

    assert summary["total_agents"] == 2
    assert summary["completed"] == 1
    assert summary["failed"] == 1
    assert summary["other"] == 0
    assert summary["success_rate"] == 50
    assert summary["total_duration_seconds"] == 5.0
    assert summary["input_tokens"] == 100
    assert summary["output_tokens"] == 50
    assert summary["total_tokens"] == 150

    assert report["agents"][0]["benchmark_result"]["run_id"] == "benchmark-1"
    assert report["agents"][1]["error"] == "RuntimeError: provider unavailable"


def test_build_report_preserves_failure_category(tmp_path):
    direct = make_execution(
        "agent-direct", "failed", error="Configuration failed",
        failure_category="configuration_error",
    )
    nested = make_execution(
        "agent-nested", "failed",
        result={"agent_result": {"failure_category": "timeout"}},
    )
    result = OrchestrationResult(
        orchestration_id="orch-categories",
        mode="same_task",
        agents=[direct, nested],
        results_dir=tmp_path,
    )

    report = build_orchestration_report(result)

    assert report["agents"][0]["failure_category"] == "configuration_error"
    assert report["agents"][1]["failure_category"] == "timeout"


def test_build_report_handles_empty_agent_list(tmp_path):
    result = OrchestrationResult(
        orchestration_id="empty-run",
        mode="same_task",
        results_dir=tmp_path,
    )

    report = build_orchestration_report(result)

    assert report["summary"]["total_agents"] == 0
    assert report["summary"]["success_rate"] == 0
    assert report["summary"]["total_duration_seconds"] == 0


def test_save_report_writes_json_and_updates_result(tmp_path):
    result = OrchestrationResult(
        orchestration_id="orch-save",
        mode="different_tasks",
        agents=[
            make_execution(
                "agent-1",
                "failed",
                error="test failure",
            )
        ],
        results_dir=tmp_path,
    )

    report_file = save_orchestration_report(result)

    expected = (
        Path(tmp_path)
        / "orchestration"
        / "orch-save"
        / "report.json"
    )

    assert report_file == expected
    assert result.report_file == expected
    assert result.report_error is None
    assert expected.is_file()

    saved = json.loads(expected.read_text(encoding="utf-8"))

    assert saved["orchestration_id"] == "orch-save"
    assert saved["summary"]["failed"] == 1
    assert saved["agents"][0]["error"] == "test failure"
