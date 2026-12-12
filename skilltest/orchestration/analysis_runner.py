
import json
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from datetime import datetime, timezone
from skilltest.adapters.base import AgentTask
from skilltest.adapters.errors import classify_common_error, safe_error_message, safe_exception_message
from skilltest.orchestration.analysis_manifest import AnalysisManifest
from skilltest.orchestration.analysis_workspace import (
    create_agent_workspace,
)
from skilltest.orchestration.runner import ADAPTERS
from skilltest.paths import get_default_runs_dir



@dataclass
class AnalysisAgentExecution:
    agent_id: str
    provider: str
    model: str
    status: str = "queued"
    response: str | None = None
    error: str | None = None
    failure_category: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    duration_seconds: float | None = None
    tool_calls: list = field(default_factory=list)


@dataclass
class AnalysisRunResult:
    run_id: str
    results_dir: Path
    agents: list[AnalysisAgentExecution] = field(default_factory=list)
    summary_error: str | None = None


def run_analysis_agents(
    manifest: AnalysisManifest,
    *,
    output_dir=None,
    max_tool_calls=10,
    provider_limits=None,
):
    if max_tool_calls < 0:
        raise ValueError("max_tool_calls cannot be negative")

    parallel = manifest.parallel

    if parallel < 1:
        raise ValueError("parallel must be at least 1")

    run_id = uuid.uuid4().hex

    results_dir = (
        Path(output_dir).expanduser()
        if output_dir is not None
        else get_default_runs_dir() / "analysis"
    )

    results_dir = results_dir.resolve() / run_id
    results_dir.mkdir(parents=True, exist_ok=False)

    provider_limits = provider_limits or {}
    provider_semaphores = {}

    for provider, limit in provider_limits.items():
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError(
                f"Provider limit for '{provider}' must be a positive integer"
            )

        provider_semaphores[provider.lower()] = threading.Semaphore(limit)

    executions = [
        AnalysisAgentExecution(
            agent_id=agent.id,
            provider=agent.provider,
            model=agent.model,
        )
        for agent in manifest.agents
    ]

    execution_lookup = {
        execution.agent_id: execution
        for execution in executions
    }

    def execute_agent(spec):
        execution = execution_lookup[spec.id]
        execution.status = "running"
        started = monotonic()

        try:
            adapter_class = ADAPTERS.get(spec.provider)

            if adapter_class is None:
                raise ValueError(
                    f"Unsupported provider: {spec.provider}"
                )

            semaphore = provider_semaphores.get(spec.provider.lower())

            with semaphore if semaphore else _NoopContext():
                adapter = adapter_class(
                    model=spec.model,
                    max_tool_calls=max_tool_calls,
                    tool_profile="read_only",
                )

                with TemporaryDirectory(
                    prefix=f"tameshi-{spec.id}-"
                ) as temporary_directory:
                    workspace = create_agent_workspace(
                        project_root=manifest.project_root,
                        workspace_root=Path(temporary_directory),
                        agent_id=spec.id,
                        files=spec.files,
                        shared_files=manifest.shared_files,
                    )

                    prompt = (
                        f"{spec.task}\n\n"
                        "You are performing a read-only code review in an isolated workspace.\n"
                        "Use the available tools to inspect the assigned files.\n"
                        "Tool arguments MUST be valid JSON objects.\n"
                        'For read_file, use {"path": "relative/path"}.\n'
                        'For list_files, use {"path": "relative/directory"}.\n'
                        'For search_files, use {"query": "text", "path": "relative/directory"}.\n'
                        "Never modify, create, or delete files.\n"
                        "Base your response on actual file contents.\n"
                        "Return a substantive final response."
                    )

                    result = adapter.run(
                        AgentTask(
                            prompt=prompt,
                            workspace=workspace,
                        )
                    )

                execution.response = result.response
                execution.error = result.error
                execution.failure_category = getattr(result, "failure_category", None)
                execution.input_tokens = result.input_tokens
                execution.output_tokens = result.output_tokens
                execution.total_tokens = result.total_tokens
                execution.duration_seconds = result.duration_seconds
                execution.tool_calls = [
                    asdict(tool_call)
                    for tool_call in result.tool_calls
                ]

                execution.status = (
                    "completed"
                    if result.success and result.response and result.response.strip()
                    else "failed"
                )

                if result.success and not (result.response or "").strip():
                    execution.error = safe_error_message("empty_response")
                    execution.failure_category = "empty_response"

        except Exception as error:
            category = classify_common_error(error)
            execution.error = (
                f"{type(error).__name__}: {error}"
                if category == "agent_error"
                else safe_error_message(category)
            )
            execution.failure_category = category
            execution.status = "failed"

        finally:
            if execution.duration_seconds is None:
                execution.duration_seconds = monotonic() - started

            try:
                save_agent_result(results_dir, execution)
            except Exception as save_error:
                execution.status = "failed"
                message = safe_exception_message(save_error)

                if execution.error:
                    execution.error += (
                        f"; additionally, failed to save result: {message}"
                    )
                else:
                    execution.error = f"Failed to save agent result: {message}"

        return execution

    started_at = datetime.now(timezone.utc).isoformat()
    run_started = monotonic()
    with ThreadPoolExecutor(max_workers=parallel) as executor:
        futures = [
            executor.submit(execute_agent, spec)
            for spec in manifest.agents
        ]



        for future in as_completed(futures):
            future.result()

    total_duration_seconds = monotonic() - run_started
        

    summary_error = None

    try:
        save_run_summary(
            run_id,
            results_dir,
            executions,
            started_at=started_at,
            total_duration_seconds=total_duration_seconds,
        )
    except Exception as error:
        summary_error = safe_exception_message(error)

    return AnalysisRunResult(
        run_id=run_id,
        results_dir=results_dir,
        agents=executions,
        summary_error=summary_error,
    )


class _NoopContext:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False


def save_agent_result(results_dir, execution):
    agent_dir = results_dir / execution.agent_id
    agent_dir.mkdir(parents=True, exist_ok=True)

    output_path = agent_dir / "result.json"

    output_path.write_text(
        json.dumps(asdict(execution), indent=2),
        encoding="utf-8",
    )


def save_run_summary(
    run_id,
    results_dir,
    executions,
    *,
    started_at=None,
    total_duration_seconds=None,
):
    total_agents = len(executions)

    completed = sum(
        agent.status == "completed"
        for agent in executions
    )
    failed = sum(
        agent.status == "failed"
        for agent in executions
    )

    input_tokens = sum(
        agent.input_tokens or 0
        for agent in executions
    )
    output_tokens = sum(
        agent.output_tokens or 0
        for agent in executions
    )
    total_tokens = sum(
        agent.total_tokens or 0
        for agent in executions
    )

    success_rate = (
        completed / total_agents * 100
        if total_agents else 0
    )

    status = (
        "failed" if total_agents == 0
        else "completed" if completed == total_agents
        else "partial" if completed > 0
        else "failed"
    )

    summary = {
        "schema_version": 1,
        "report_type": "analysis",
        "run_id": run_id,
        "status": status,
        "started_at": started_at,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_agents": total_agents,
        "completed": completed,
        "failed": failed,
        "success_rate": success_rate,
        "total_duration_seconds": total_duration_seconds,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total_tokens,
        "agents": [
            {
                "agent_id": agent.agent_id,
                "provider": agent.provider,
                "model": agent.model,
                "status": agent.status,
                "duration_seconds": agent.duration_seconds,
                "input_tokens": agent.input_tokens,
                "output_tokens": agent.output_tokens,
                "total_tokens": agent.total_tokens,
                "error": agent.error,
                "failure_category": agent.failure_category,
                "result_file": str(
                    results_dir / agent.agent_id / "result.json"
                ),
            }
            for agent in executions
        ],
    }

    (results_dir / "summary.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )
