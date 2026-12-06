
import threading
import uuid

from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import nullcontext
from pathlib import Path
from time import monotonic

from skilltest.adapters.base import AgentTask
from skilltest.paths import get_default_runs_dir
from skilltest.orchestration.analysis_manifest import (
    load_analysis_manifest,
)
from skilltest.orchestration.analysis_models import (
    AnalysisExecution,
    AnalysisRun,
)
from skilltest.orchestration.analysis_workspace import (
    create_agent_workspace,
)
from skilltest.orchestration.runner import ADAPTERS


def run_analysis(
    manifest_path,
    *,
    runs_dir=None,
    provider_limits=None,
    on_update=None,
):
    manifest = load_analysis_manifest(manifest_path)

    provider_limits = provider_limits or {}

    for provider, limit in provider_limits.items():
        if (
            isinstance(limit, bool)
            or not isinstance(limit, int)
            or limit < 1
        ):
            raise ValueError(
                f"Provider limit for {provider} must be a positive integer"
            )

    for agent in manifest.agents:
        if agent.provider not in ADAPTERS:
            raise ValueError(
                f"Unsupported provider: {agent.provider}"
            )

    run_id = uuid.uuid4().hex

    results_dir = (
        Path(runs_dir).expanduser()
        if runs_dir
        else get_default_runs_dir()
    )

    workspace_root = (
        results_dir / "analysis" / run_id / "workspaces"
    )

    workspace_root.mkdir(parents=True, exist_ok=False)

    executions = [
        AnalysisExecution(agent_id=spec.id, spec=spec)
        for spec in manifest.agents
    ]

    result = AnalysisRun(
        run_id=run_id,
        agents=executions,
        results_dir=results_dir / "analysis" / run_id,
    )

    lock = threading.Lock()

    provider_semaphores = {
        provider: threading.BoundedSemaphore(limit)
        for provider, limit in provider_limits.items()
    }

    def notify():
        if on_update is not None:
            on_update(result)

    def execute_agent(execution):
        semaphore = provider_semaphores.get(
            execution.spec.provider
        )

        provider_slot = (
            semaphore if semaphore is not None else nullcontext()
        )

        try:
            with provider_slot:
                with lock:
                    execution.status = "running"
                    execution.started_at = monotonic()

                notify()

                execution.workspace = create_agent_workspace(
                    project_root=manifest.project_root,
                    workspace_root=workspace_root,
                    agent_id=execution.agent_id,
                    files=execution.spec.files,
                    shared_files=manifest.shared_files,
                )

                adapter_class = ADAPTERS[execution.spec.provider]

                adapter = adapter_class(
                    model=execution.spec.model,
                    tool_profile="read_only",
                )

                prompt = (
                    "You are performing a read-only code review.\n"
                    "You may inspect and search the files in your "
                    "workspace, but you must not modify them.\n"
                    "Only analyze the files provided in your workspace.\n\n"
                    f"Review task:\n{execution.spec.task}\n\n"
                    "Provide specific findings with file paths, line "
                    "numbers where possible, severity, and explanations. "
                    "If you find no issues, say so clearly."
                )

                agent_result = adapter.run(
                    AgentTask(
                        prompt=prompt,
                        workspace=execution.workspace,
                    )
                )

                with lock:
                    execution.result = agent_result
                    execution.status = (
                        "completed"
                        if agent_result.success
                        else "failed"
                    )

                    if not agent_result.success:
                        execution.error = agent_result.error

        except Exception as error:
            with lock:
                execution.error = (
                    f"{type(error).__name__}: {error}"
                )
                execution.status = "failed"

        finally:
            with lock:
                execution.finished_at = monotonic()

            notify()

    notify()

    with ThreadPoolExecutor(
        max_workers=manifest.parallel,
        thread_name_prefix="tameshi-analysis",
    ) as executor:
        futures = [
            executor.submit(execute_agent, execution)
            for execution in executions
        ]

        for future in as_completed(futures):
            future.result()

    return result
