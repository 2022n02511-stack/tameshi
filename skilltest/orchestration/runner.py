
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from time import monotonic
from contextlib import nullcontext
from skilltest.adapters.claude import ClaudeAdapter
from skilltest.adapters.gemini import GeminiAdapter
from skilltest.adapters.groq import GroqAdapter
from skilltest.adapters.mistral import MistralAdapter
from skilltest.adapters.openai import OpenAIAdapter
from skilltest.adapters.errors import classify_common_error, safe_error_message, safe_exception_message
from skilltest.paths import get_default_runs_dir

from skilltest.orchestration.models import (
    AgentConfig,
    AgentExecution,
    OrchestrationResult,
)
from skilltest.runner import run_task
from skilltest.orchestration.report import save_orchestration_report


ADAPTERS = {
    "openai": OpenAIAdapter,
    "claude": ClaudeAdapter,
    "gemini": GeminiAdapter,
    "groq": GroqAdapter,
    "mistral": MistralAdapter,
}


def create_adapter(
    config: AgentConfig,
    rate_limiters=None,
):
    adapter_class = ADAPTERS.get(config.provider)

    if adapter_class is None:
        raise ValueError(f"Unsupported provider: {config.provider}")

    kwargs = {
        "model": config.model,
        "max_tool_calls": config.max_tool_calls,
    }

    if rate_limiters is not None:
        kwargs["rate_limiter"] = rate_limiters.get(config.provider)

    return adapter_class(**kwargs)


def run_agents(
    configs: list[AgentConfig],
    *,
    mode: str,
    parallel: int = 3,
    runs_dir=None,
    provider_limits: dict[str, int] | None = None,
    rate_limiters: dict | None = None,
    on_update=None,
) -> OrchestrationResult:

    if not configs:
        raise ValueError("At least one agent configuration is required")

    if mode not in {"same_task", "different_tasks"}:
        raise ValueError(f"Unsupported orchestration mode: {mode}")

    if parallel < 1:
        raise ValueError("parallel must be at least 1")

    provider_limits = provider_limits or {}

    for provider, limit in provider_limits.items():
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError(
                f"Provider limit for {provider} must be a positive integer"
            )

    for config in configs:
        if config.provider not in ADAPTERS:
            raise ValueError(f"Unsupported provider: {config.provider}")

        if not config.model.strip():
            raise ValueError("Agent model cannot be empty")

        if config.max_tool_calls < 0:
            raise ValueError("max_tool_calls cannot be negative")

    if mode == "same_task":
        task_ids = {config.task.id for config in configs}

        if len(task_ids) != 1:
            raise ValueError(
                "All agents must use the same task in same_task mode"
            )

    if mode == "different_tasks":
        task_ids = [config.task.id for config in configs]

        if len(set(task_ids)) != len(task_ids):
            raise ValueError(
                "Each agent must receive a different task in different_tasks mode"
            )

    orchestration_id = uuid.uuid4().hex

    executions = [
        AgentExecution(
            agent_id=f"agent-{index + 1}",
            config=config,
        )
        for index, config in enumerate(configs)
    ]

    result = OrchestrationResult(
        orchestration_id=orchestration_id,
        mode=mode,
        agents=executions,
        results_dir=runs_dir or get_default_runs_dir(),
    )

    lock = threading.Lock()

    provider_semaphores = {
        provider: threading.BoundedSemaphore(limit)
        for provider, limit in provider_limits.items()
    }

    def notify():
        if on_update is not None:
            on_update(result)

    notify()
    
    def execute_agent(execution: AgentExecution):
        semaphore = provider_semaphores.get(
            execution.config.provider
        )

        provider_slot = (
            semaphore if semaphore is not None else nullcontext()
        )

        try:
            # Remains queued while waiting for a provider slot.
            with provider_slot:
                with lock:
                    execution.status = "running"
                    execution.started_at = monotonic()

                notify()

                adapter = create_adapter(
                    execution.config,
                    rate_limiters=rate_limiters,
                )

                run_result = run_task(
                    task=execution.config.task,
                    adapter=adapter,
                    provider=execution.config.provider,
                    runs_dir=result.results_dir,
                )

                with lock:
                    execution.result = run_result
                    execution.status = "completed"

        except Exception as error:
            category = classify_common_error(error)
            message = (
                f"{type(error).__name__}: {error}"
                if category == "agent_error"
                else safe_error_message(category)
            )
            with lock:
                execution.failure_category = category
                execution.error = message
                execution.status = "failed"

        finally:
            with lock:
                execution.finished_at = monotonic()

            notify()

    with ThreadPoolExecutor(
        max_workers=parallel,
        thread_name_prefix="tameshi-agent",
    ) as executor:

        futures = [
            executor.submit(execute_agent, execution)
            for execution in executions
        ]

        for future in as_completed(futures):
            future.result()

    try:
        save_orchestration_report(result)
    except Exception as error:
        result.report_error = safe_exception_message(error)

    return result
