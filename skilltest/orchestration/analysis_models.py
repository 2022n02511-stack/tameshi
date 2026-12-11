
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from skilltest.adapters.base import AgentResult
from skilltest.orchestration.analysis_manifest import AnalysisAgentSpec


AnalysisStatus = Literal[
    "queued",
    "running",
    "completed",
    "failed",
]


@dataclass
class AnalysisExecution:
    agent_id: str
    spec: AnalysisAgentSpec
    status: AnalysisStatus = "queued"
    workspace: Path | None = None
    result: AgentResult | None = None
    error: str | None = None
    started_at: float | None = None
    finished_at: float | None = None


@dataclass
class AnalysisRun:
    run_id: str
    agents: list[AnalysisExecution] = field(default_factory=list)
    results_dir: Path | None = None
