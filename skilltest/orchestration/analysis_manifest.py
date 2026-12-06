
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass
class AnalysisAgentSpec:
    id: str
    provider: str
    model: str
    task: str
    files: list[Path]


@dataclass
class AnalysisManifest:
    project_root: Path
    parallel: int
    shared_files: list[Path]
    agents: list[AnalysisAgentSpec]


def _require_string(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"'{field}' must be a non-empty string")

    return value.strip()


def _resolve_files(values, field, project_root):
    if not isinstance(values, list):
        raise ValueError(f"'{field}' must be a list of paths")

    resolved = []

    for value in values:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"Every entry in '{field}' must be a non-empty path"
            )

        candidate = (project_root / value).resolve()

        if not candidate.is_relative_to(project_root):
            raise ValueError(
                f"Path escapes project root: {value}"
            )

        if not candidate.exists():
            raise ValueError(f"Path does not exist: {value}")

        if not candidate.is_file() and not candidate.is_dir():
            raise ValueError(f"Path is not a file or directory: {value}")

        resolved.append(candidate)

    return resolved


def load_analysis_manifest(manifest_path):
    manifest_path = Path(manifest_path).expanduser().resolve()

    if not manifest_path.is_file():
        raise ValueError(
            f"Manifest file not found: {manifest_path}"
        )

    try:
        with manifest_path.open(encoding="utf-8") as file:
            data = json.load(file)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"Invalid JSON in manifest: {error}"
        ) from error

    if not isinstance(data, dict):
        raise ValueError("Manifest must contain a JSON object")

    project_root_value = data.get("project_root", ".")

    if not isinstance(project_root_value, str) or not project_root_value.strip():
        raise ValueError("'project_root' must be a non-empty path")

    project_root = (
        manifest_path.parent / project_root_value
    ).resolve()

    if not project_root.is_dir():
        raise ValueError(
            f"Project root directory not found: {project_root}"
        )

    parallel = data.get("parallel", 3)

    if isinstance(parallel, bool) or not isinstance(parallel, int) or parallel < 1:
        raise ValueError("'parallel' must be a positive integer")

    shared_files = _resolve_files(
        data.get("shared_files", []),
        "shared_files",
        project_root,
    )

    raw_agents = data.get("agents")

    if not isinstance(raw_agents, list) or not raw_agents:
        raise ValueError("'agents' must be a non-empty list")

    agents = []
    agent_ids = set()

    for index, raw_agent in enumerate(raw_agents):
        field = f"agents[{index}]"

        if not isinstance(raw_agent, dict):
            raise ValueError(f"'{field}' must be an object")

        agent_id = _require_string(
            raw_agent.get("id"),
            f"{field}.id",
        )

        if (
            agent_id in {".", ".."}
            or "/" in agent_id
            or "\\" in agent_id
            or Path(agent_id).name != agent_id
        ):
            raise ValueError(
                f"Invalid agent ID: {agent_id}. "
                "Agent IDs must be safe directory names."
            )

        if agent_id in agent_ids:
            raise ValueError(f"Duplicate agent ID: {agent_id}")

        agent_ids.add(agent_id)

        agent_ids.add(agent_id)

        provider = _require_string(
            raw_agent.get("provider"),
            f"{field}.provider",
        ).lower()

        model = _require_string(
            raw_agent.get("model"),
            f"{field}.model",
        )

        task = _require_string(
            raw_agent.get("task"),
            f"{field}.task",
        )

        files = _resolve_files(
            raw_agent.get("files"),
            f"{field}.files",
            project_root,
        )

        if not files:
            raise ValueError(
                f"'{field}.files' must contain at least one path"
            )

        agents.append(
            AnalysisAgentSpec(
                id=agent_id,
                provider=provider,
                model=model,
                task=task,
                files=files,
            )
        )

    return AnalysisManifest(
        project_root=project_root,
        parallel=parallel,
        shared_files=shared_files,
        agents=agents,
    )
