import json
import shutil
import subprocess
import sys
import uuid

from dataclasses import dataclass
from pathlib import Path

from skilltest.adapters.base import AgentTask, AgentResult
from skilltest.task_loader import BenchmarkTask


@dataclass
class BenchmarkRunResult:
    run_id: str
    task_id: str
    provider: str
    model: str
    agent_success: bool
    evaluation_passed: bool
    agent_result: AgentResult
    evaluation_output: str
    evaluation_error: str | None
    workspace: Path
    result_file: Path


def agent_result_to_dict(result: AgentResult) -> dict:
    return {
        "response": result.response,
        "success": result.success,
        "error": result.error,
        "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
        "total_tokens": result.total_tokens,
        "duration_seconds": result.duration_seconds,
        "tool_calls": [
            {
                "name": call.name,
                "arguments": call.arguments,
                "success": call.success,
                "duration_seconds": call.duration_seconds,
                "error": call.error,
            }
            for call in result.tool_calls
        ],
    }


def run_evaluator(
    task: BenchmarkTask,
    workspace: Path,
) -> tuple[bool, str, str | None]:

    environment = {
        **__import__("os").environ,
        "SKILLTEST_WORKSPACE": str(workspace.resolve()),
    }

    command = [
        sys.executable,
        "-m",
        "pytest",
        str(task.tests_dir),
        "-v",
    ]

    try:
        completed = subprocess.run(
            command,
            cwd=workspace,
            env=environment,
            capture_output=True,
            text=True,
            timeout=task.timeout_seconds,
        )

        output = completed.stdout + completed.stderr

        return (
            completed.returncode == 0,
            output,
            None if completed.returncode == 0 else (
                f"Evaluator exited with code {completed.returncode}"
            ),
        )

    except subprocess.TimeoutExpired as error:
        output = error.stdout or ""
        if isinstance(output, bytes):
            output = output.decode(errors="replace")

        return (
            False,
            output,
            f"Evaluator timed out after {task.timeout_seconds} seconds",
        )


def run_task(
    task: BenchmarkTask,
    adapter,
    provider: str,
    runs_dir: Path = Path("runs"),
) -> BenchmarkRunResult:

    runs_dir = Path(runs_dir)
    run_id = uuid.uuid4().hex
    model = adapter.model

    run_directory = runs_dir.resolve() / run_id
    workspace = run_directory / "workspace"

    workspace.mkdir(parents=True)

    # Copy task setup files into the agent's workspace.
    shutil.copytree(
        task.setup_dir,
        workspace,
        dirs_exist_ok=True,
    )

    # Run the agent.
    try:
        agent_result = adapter.run(
            AgentTask(
                prompt=task.prompt,
                workspace=workspace,
            )
        )
    except Exception as error:
        agent_result = AgentResult(
            response="",
            success=False,
            error=f"{type(error).__name__}: {error}",
        )

    # Evaluate the workspace independently.
    evaluation_passed, evaluation_output, evaluation_error = (
        run_evaluator(task, workspace)
    )

    result_file = run_directory / "result.json"

    result = BenchmarkRunResult(
        run_id=run_id,
        task_id=task.id,
        provider=provider,
        model=model,
        agent_success=agent_result.success,
        evaluation_passed=evaluation_passed,
        agent_result=agent_result,
        evaluation_output=evaluation_output,
        evaluation_error=evaluation_error,
        workspace=workspace,
        result_file=result_file,
    )

    # Save a record of this run.
    record = {
        "run_id": run_id,
        "task_id": task.id,
        "provider": provider,
        "model": model,
        "agent_success": agent_result.success,
        "evaluation_passed": evaluation_passed,
        "agent_result": agent_result_to_dict(agent_result),
        "evaluation_output": evaluation_output,
        "evaluation_error": evaluation_error,
        "workspace": str(workspace),
}

    result_file.write_text(
        json.dumps(record, indent=2),
        encoding="utf-8",
    )

    return result