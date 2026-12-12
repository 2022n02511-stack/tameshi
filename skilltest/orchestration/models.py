from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from skilltest.task_loader import BenchmarkTask
from skilltest.runner import BenchmarkRunResult


AgentStatus = Literal[
    "queued",
    "running",
    "completed",
    "failed",
]


@dataclass
class AgentConfig:
    provider: str
    model: str
    task: BenchmarkTask
    max_tool_calls: int = 10


@dataclass
class AgentExecution:
    agent_id: str
    config: AgentConfig
    status: AgentStatus = "queued"
    result: BenchmarkRunResult | None = None
    error: str | None = None
    failure_category: str | None = None
    started_at: float | None = None
    finished_at: float | None = None


@dataclass
class OrchestrationResult:
    orchestration_id: str
    mode: Literal["same_task", "different_tasks"]
    agents: list[AgentExecution] = field(default_factory=list)
    results_dir: Path | None = None
    report_file: Path | None = None
    report_error: str | None = None
