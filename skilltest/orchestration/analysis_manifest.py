
import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class AgentSpec:
    id: str
    provider: str
    model: str
    task: str
    files: list[Path]
    role: str = "analyst"
    permissions: str = "read_only"
    workspace_mode: str = "isolated"
    depends_on: list[str] = field(default_factory=list)


@dataclass
class AgentManifest:
    project_root: Path
    parallel: int
    shared_files: list[Path]
    agents: list[AgentSpec]
    version: int = 1
    provider_limits: dict[str, int] = field(default_factory=dict)


# Backward compatibility with the existing analysis architecture.
AnalysisAgentSpec = AgentSpec
AnalysisManifest = AgentManifest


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
            raise ValueError(f"Path escapes project root: {value}")

        if not candidate.exists():
            raise ValueError(f"Path does not exist: {value}")

        if not candidate.is_file() and not candidate.is_dir():
            raise ValueError(
                f"Path is not a file or directory: {value}"
            )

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

    version = data.get("version", 1)

    if isinstance(version, bool) or version != 1:
        raise ValueError("Only manifest version 1 is supported")

    project_root_value = data.get("project_root", ".")

    if (
        not isinstance(project_root_value, str)
        or not project_root_value.strip()
    ):
        raise ValueError(
            "'project_root' must be a non-empty path"
        )

    project_root = (
        manifest_path.parent / project_root_value
    ).resolve()

    if not project_root.is_dir():
        raise ValueError(
            f"Project root directory not found: {project_root}"
        )

    execution = data.get("execution", {})

    if not isinstance(execution, dict):
        raise ValueError("'execution' must be an object")

    parallel = execution.get(
        "parallel",
        data.get("parallel", 3),
    )

    if (
        isinstance(parallel, bool)
        or not isinstance(parallel, int)
        or parallel < 1
    ):
        raise ValueError(
            "'execution.parallel' must be a positive integer"
        )

    # Provider concurrency limits are optional.
    provider_limits = execution.get("provider_limits", {})

    if not isinstance(provider_limits, dict):
        raise ValueError(
            "'execution.provider_limits' must be an object"
        )

    for provider, limit in provider_limits.items():
        if (
            not isinstance(provider, str)
            or not provider.strip()
            or isinstance(limit, bool)
            or not isinstance(limit, int)
            or limit < 1
        ):
            raise ValueError(
                "'execution.provider_limits' must map provider names "
                "to positive integers"
            )

    provider_limits = {
        provider.strip().lower(): limit
        for provider, limit in provider_limits.items()
    }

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
        field_name = f"agents[{index}]"

        if not isinstance(raw_agent, dict):
            raise ValueError(
                f"'{field_name}' must be an object"
            )

        agent_id = _require_string(
            raw_agent.get("id"),
            f"{field_name}.id",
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

        provider = _require_string(
            raw_agent.get("provider"),
            f"{field_name}.provider",
        ).lower()

        model = _require_string(
            raw_agent.get("model"),
            f"{field_name}.model",
        )

        task = _require_string(
            raw_agent.get("task"),
            f"{field_name}.task",
        )

        role = _require_string(
            raw_agent.get("role", "analyst"),
            f"{field_name}.role",
        ).lower()

        permissions = _require_string(
            raw_agent.get("permissions", "read_only"),
            f"{field_name}.permissions",
        ).lower()

        if permissions != "read_only":
            raise ValueError(
                f"'{field_name}.permissions' currently supports "
                "only 'read_only'."
            )

        workspace = raw_agent.get(
            "workspace",
            {"mode": "isolated"},
        )

        if not isinstance(workspace, dict):
            raise ValueError(
                f"'{field_name}.workspace' must be an object"
            )

        workspace_mode = _require_string(
            workspace.get("mode", "isolated"),
            f"{field_name}.workspace.mode",
        ).lower()

        if workspace_mode != "isolated":
            raise ValueError(
                f"'{field_name}.workspace.mode' currently supports "
                "only 'isolated'."
            )

        depends_on = raw_agent.get("depends_on", [])

        if not isinstance(depends_on, list):
            raise ValueError(
                f"'{field_name}.depends_on' must be a list"
            )

        if depends_on:
            raise ValueError(
                f"'{field_name}.depends_on' is not supported yet. "
                "Dependency scheduling will be added separately."
            )

        files = _resolve_files(
            raw_agent.get("files"),
            f"{field_name}.files",
            project_root,
        )

        if not files:
            raise ValueError(
                f"'{field_name}.files' must contain at least one path"
            )

        agents.append(
            AgentSpec(
                id=agent_id,
                provider=provider,
                model=model,
                task=task,
                files=files,
                role=role,
                permissions=permissions,
                workspace_mode=workspace_mode,
                depends_on=depends_on,
            )
        )

    return AgentManifest(
        project_root=project_root,
        parallel=parallel,
        shared_files=shared_files,
        agents=agents,
        version=version,
        provider_limits=provider_limits,
    )
