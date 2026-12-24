import json
import shutil
import subprocess
import sys
import uuid
import hashlib
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime, timezone
from skilltest.adapters.base import AgentTask, AgentResult
from skilltest.task_loader import BenchmarkTask
from skilltest.paths import get_default_runs_dir
from skilltest.adapters.errors import classify_common_error

@dataclass
class BenchmarkRunResult:
    run_id: str
    task_id: str
    provider: str
    model: str
    condition: str
    agent_success: bool
    evaluation_passed: bool | None
    evaluation_skipped: bool
    agent_result: AgentResult
    evaluation_output: str
    evaluation_error: str | None
    workspace: Path
    result_file: Path
    observation_valid: bool = True
    failure_stage: str | None = None
    evaluation_failure_category: str | None = None
    fatal_error: bool = False
    repetition: int | None = None


def agent_result_to_dict(result: AgentResult) -> dict:
    return {
        "response": result.response,
        "success": result.success,
        "error": result.error,
        "failure_category": result.failure_category,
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

INFRASTRUCTURE_FAILURES = {
    "timeout",
    "rate_limit",
    "connection_error",
    "server_error",
}

FATAL_FAILURES = {
    "authentication_error",
    "configuration_error",
    "provider_api_error",
}

def run_evaluator(
    task: BenchmarkTask,
    workspace: Path,
) -> tuple[bool, str, str | None]:

    import os

    environment = {
        **os.environ,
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
            encoding="utf-8",
            errors="replace",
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
            output = output.decode("utf-8", errors="replace")

        return (
            False,
            output,
            f"Evaluator timed out after {task.timeout_seconds} seconds",
        )

    except OSError as error:
        return (
            False,
            "",
            f"Could not execute evaluator: {type(error).__name__}: {error}",
        )

def build_condition_prompt(
    task_prompt: str,
    condition: str,
    context_file: Path | None = None,
) -> str:

    if condition not in {"baseline", "skill", "control"}:
        raise ValueError(f"Unknown experiment condition: {condition}")

    if condition == "baseline":
        if context_file is not None:
            raise ValueError("Baseline cannot receive additional context")

        return task_prompt

    if context_file is None:
        raise ValueError(
            f"The {condition} condition requires a context file"
        )

    context_file = Path(context_file).resolve()

    if not context_file.is_file():
        raise FileNotFoundError(
            f"Context file not found: {context_file}"
        )

    context = context_file.read_text(encoding="utf-8")

    if condition == "skill":
        heading = "Skill instructions"
        instruction = "Follow these instructions when completing the task."
    else:
        heading = "Additional reference material"
        instruction = "Here is some additional reference material."

    return (
        f"{task_prompt}\n\n"
        f"--- {heading} ---\n"
        f"{instruction}\n\n"
        f"{context}"
    )

def run_task(
    task: BenchmarkTask,
    adapter,
    provider: str,
    runs_dir: Path | None = None,
    condition: str = "baseline",
    context_file: Path | None = None,
    repetition: int | None = None,
) -> BenchmarkRunResult:

    runs_dir = Path(runs_dir) if runs_dir is not None else get_default_runs_dir()
    run_id = uuid.uuid4().hex
    started_at = datetime.now(timezone.utc).isoformat()
    model = adapter.model

    run_directory = runs_dir.resolve() / run_id
    workspace = run_directory / "workspace"

    workspace.mkdir(parents=True)

    shutil.copytree(
        task.setup_dir,
        workspace,
        dirs_exist_ok=True,
    )

    prompt = build_condition_prompt(
        task.prompt,
        condition,
        context_file,
    )

    prompt_hash = hashlib.sha256(
        prompt.encode("utf-8")
    ).hexdigest()

    context_hash = (
        hashlib.sha256(Path(context_file).read_bytes()).hexdigest()
        if context_file is not None
        else None
    )

    # Preserve the exact prompt sent to the agent.
    prompt_file = run_directory / "prompt.txt"
    prompt_file.write_text(
        prompt,
        encoding="utf-8",
    )

    try:
        agent_result = adapter.run(
            AgentTask(
                prompt=prompt,
                workspace=workspace,
            )
        )

    except Exception as error:
        category = classify_common_error(error)

        agent_result = AgentResult(
            response="",
            success=False,
            error=f"{type(error).__name__}: {error}",
            failure_category=category,
        )

    observation_valid = True
    failure_stage = None
    evaluation_failure_category = None
    fatal_error = False

    evaluation_skipped = not agent_result.success

    if evaluation_skipped:
        evaluation_passed = None
        evaluation_output = ""
        evaluation_error = "Skipped because agent execution failed"

        category = agent_result.failure_category
        failure_stage = "agent"

        if category in INFRASTRUCTURE_FAILURES:
            observation_valid = False

        elif category in FATAL_FAILURES:
            observation_valid = False
            fatal_error = True

    else:
        evaluation_passed, evaluation_output, evaluation_error = (
            run_evaluator(task, workspace)
        )

        if evaluation_error is not None:
            failure_stage = "evaluator"

            if evaluation_error.startswith("Could not execute evaluator:"):
                observation_valid = False
                evaluation_failure_category = "evaluator_infrastructure_error"

            elif evaluation_error.startswith("Evaluator timed out"):
                # The evaluator ran but did not finish.
                # Treat this as a valid failed task observation.
                evaluation_failure_category = "evaluation_timeout"

            else:
                evaluation_failure_category = "evaluation_failed"

    result_file = run_directory / "result.json"

    result = BenchmarkRunResult(
        run_id=run_id,
        task_id=task.id,
        provider=provider,
        model=model,
        condition=condition,
        agent_success=agent_result.success,
        evaluation_passed=evaluation_passed,
        evaluation_skipped=evaluation_skipped,
        agent_result=agent_result,
        evaluation_output=evaluation_output,
        evaluation_error=evaluation_error,
        workspace=workspace,
        result_file=result_file,
        observation_valid=observation_valid,
        failure_stage=failure_stage,
        evaluation_failure_category=evaluation_failure_category,
        fatal_error=fatal_error,
        repetition=repetition,
    )

    record = {
        "run_id": run_id,
        "task_id": task.id,
        "started_at": started_at,
        "provider": provider,
        "model": model,
        "condition": condition,
        "context_file": (
            str(Path(context_file).resolve())
            if context_file is not None
            else None
        ),
        "prompt_hash": prompt_hash,
        "context_hash": context_hash,
        "agent_success": agent_result.success,
        "evaluation_passed": evaluation_passed,
        "evaluation_skipped": evaluation_skipped,
        "agent_result": agent_result_to_dict(agent_result),
        "evaluation_output": evaluation_output,
        "evaluation_error": evaluation_error,
        "workspace": str(workspace),
        "failure_category": agent_result.failure_category,
        "end_to_end_success": (
            agent_result.success and evaluation_passed is True
        ),
        "observation_valid": observation_valid,
        "failure_stage": failure_stage,
        "evaluation_failure_category": evaluation_failure_category,
        "fatal_error": fatal_error,
        "repetition": repetition
    }

    result_file.write_text(
        json.dumps(record, indent=2),
        encoding="utf-8",
    )

    return result