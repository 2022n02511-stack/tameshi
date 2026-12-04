from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass
class AgentTask:
    prompt: str
    workspace: Path


@dataclass
class AgentResult:
    response: str
    success: bool
    error: str | None = None


class AgentAdapter(Protocol):
    def run(self, task: AgentTask) -> AgentResult:
        ...