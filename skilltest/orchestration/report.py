
import json
from datetime import datetime, timezone
from pathlib import Path

from skilltest.runner import BenchmarkRunResult, agent_result_to_dict


def _serialize_benchmark_result(result):
    if result is None:
        return None

    if isinstance(result, dict):
        return result

    if not isinstance(result, BenchmarkRunResult):
        return {
            "value": str(result),
            "serialization_note": "Unexpected benchmark result type",
        }

    return {
        "run_id": result.run_id,
        "task_id": result.task_id,
        "provider": result.provider,
        "model": result.model,
        "condition": result.condition,
        "agent_success": result.agent_success,
        "evaluation_passed": result.evaluation_passed,
        "evaluation_skipped": result.evaluation_skipped,
        "agent_result": agent_result_to_dict(result.agent_result),
        "evaluation_output": result.evaluation_output,
        "evaluation_error": result.evaluation_error,
        "workspace": str(result.workspace),
        "result_file": str(result.result_file),
    }


def build_orchestration_report(result):
    agents = []

    for execution in result.agents:
        benchmark_result = _serialize_benchmark_result(
            execution.result
        )

        agent_result = (
            benchmark_result.get("agent_result")
            if isinstance(benchmark_result, dict)
            else None
        ) or {}

        agents.append({
            "agent_id": execution.agent_id,
            "provider": execution.config.provider,
            "model": execution.config.model,
            "task_id": execution.config.task.id,
            "status": execution.status,
            "error": execution.error,
            "failure_category": (
                execution.failure_category
                or agent_result.get("failure_category")
            ),
            "duration_seconds": (
                execution.finished_at - execution.started_at
                if execution.started_at is not None
                and execution.finished_at is not None
                else None
            ),
            "benchmark_result": benchmark_result,
            "tokens": {
                "input": agent_result.get("input_tokens"),
                "output": agent_result.get("output_tokens"),
                "total": agent_result.get("total_tokens"),
            },
        })

    completed = sum(
        agent["status"] == "completed" for agent in agents
    )
    failed = sum(
        agent["status"] == "failed" for agent in agents
    )

    start_times = [
        execution.started_at
        for execution in result.agents
        if execution.started_at is not None
    ]
    finish_times = [
        execution.finished_at
        for execution in result.agents
        if execution.finished_at is not None
    ]

    orchestration_duration = (
        max(finish_times) - min(start_times)
        if start_times and finish_times
        else 0
    )

    def token_total(key):
        return sum(
            agent["tokens"][key] or 0
            for agent in agents
        )

    return {
        "schema_version": 1,
        "report_type": "orchestration",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "orchestration_id": result.orchestration_id,
        "mode": result.mode,
        "results_dir": (
            str(result.results_dir)
            if result.results_dir is not None
            else None
        ),
        "summary": {
            "total_agents": len(agents),
            "completed": completed,
            "failed": failed,
            "other": len(agents) - completed - failed,
            "success_rate": (
                completed / len(agents) * 100
                if agents else 0
            ),
            "total_duration_seconds": 
                orchestration_duration
            ,
            "input_tokens": token_total("input"),
            "output_tokens": token_total("output"),
            "total_tokens": token_total("total"),
        },
        "agents": agents,
    }


def save_orchestration_report(result):
    report_dir = (
        Path(result.results_dir)
        / "orchestration"
        / result.orchestration_id
    )
    report_file = report_dir / "report.json"

    report = build_orchestration_report(result)

    report_dir.mkdir(parents=True, exist_ok=True)

    with report_file.open("w", encoding="utf-8") as file:
        json.dump(
            report,
            file,
            indent=2,
            ensure_ascii=False,
            default=str,
        )
        file.write("\n")

    result.report_file = report_file
    result.report_error = None

    return report_file
