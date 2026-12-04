
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol


@dataclass
class AgentTask:
    prompt: str
    workspace: Path


@dataclass
class ToolCallRecord:
    name: str
    arguments: dict[str, Any]
    success: bool
    duration_seconds: float | None = None
    error: str | None = None


@dataclass
class AgentResult:
    response: str
    success: bool
    error: str | None = None
    failure_category: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    duration_seconds: float | None = None
    tool_calls: list[ToolCallRecord] = field(default_factory=list)


class AgentAdapter(Protocol):
    def run(self, task: AgentTask) -> AgentResult:
        ...
