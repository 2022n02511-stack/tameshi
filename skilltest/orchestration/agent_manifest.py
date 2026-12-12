from dataclasses import dataclass, field
import json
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


def require_string(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"'{field}' must be a non-empty string")

    return value.strip()


def resolve_files(values, field, project_root):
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


def load_agent_manifest(manifest_path):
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

    if (
        isinstance(version, bool)
        or not isinstance(version, int)
        or version != 1
    ):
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

    normalized_provider_limits = {}

    for provider, limit in provider_limits.items():
        normalized_provider = provider.strip().lower()

        if normalized_provider in normalized_provider_limits:
            raise ValueError(
                f"Duplicate provider limit for '{normalized_provider}'"
            )

        normalized_provider_limits[normalized_provider] = limit

    provider_limits = normalized_provider_limits

    shared_files = resolve_files(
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

        agent_id = require_string(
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

        provider = require_string(
            raw_agent.get("provider"),
            f"{field_name}.provider",
        ).lower()

        model = require_string(
            raw_agent.get("model"),
            f"{field_name}.model",
        )

        task = require_string(
            raw_agent.get("task"),
            f"{field_name}.task",
        )

        role = require_string(
            raw_agent.get("role", "analyst"),
            f"{field_name}.role",
        ).lower()

        permissions = require_string(
            raw_agent.get("permissions", "read_only"),
            f"{field_name}.permissions",
        ).lower()

        if permissions not in {"read_only", "read_write"}:
            raise ValueError(
                f"Invalid permissions '{permissions}' for agent "
                f"'{agent_id}'. Supported values: read_only, read_write."
            )

        workspace = raw_agent.get(
            "workspace",
            {"mode": "isolated"},
        )

        if not isinstance(workspace, dict):
            raise ValueError(
                f"'{field_name}.workspace' must be an object"
            )

        workspace_mode = require_string(
            workspace.get("mode", "isolated"),
            f"{field_name}.workspace.mode",
        ).lower()

        if workspace_mode not in {"isolated", "shared"}:
            raise ValueError(
                f"Invalid workspace mode '{workspace_mode}' for agent "
                f"'{agent_id}'. Supported values: isolated, shared."
            )

        depends_on = raw_agent.get("depends_on", [])

        if not isinstance(depends_on, list):
            raise ValueError(
                f"'{field_name}.depends_on' must be a list"
            )

        depends_on = [
            require_string(
                dependency,
                f"{field_name}.depends_on entry",
            )
            for dependency in depends_on
        ]

        files = resolve_files(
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

    agent_ids = {agent.id for agent in agents}

    for agent in agents:
        if len(agent.depends_on) != len(set(agent.depends_on)):
            raise ValueError(
                f"Agent '{agent.id}' has duplicate dependencies"
            )

        for dependency in agent.depends_on:
            if dependency == agent.id:
                raise ValueError(
                    f"Agent '{agent.id}' cannot depend on itself"
                )

            if dependency not in agent_ids:
                raise ValueError(
                    f"Agent '{agent.id}' depends on unknown agent: "
                    f"{dependency}"
                )

    dependency_map = {
        agent.id: agent.depends_on
        for agent in agents
    }

    visited = set()
    visiting = set()

    def check_cycle(agent_id):
        if agent_id in visiting:
            raise ValueError(
                f"Circular dependency detected involving agent '{agent_id}'"
            )

        if agent_id in visited:
            return

        visiting.add(agent_id)

        for dependency in dependency_map[agent_id]:
            check_cycle(dependency)

        visiting.remove(agent_id)
        visited.add(agent_id)

    for agent_id in dependency_map:
        check_cycle(agent_id)

    return AgentManifest(
        project_root=project_root,
        parallel=parallel,
        shared_files=shared_files,
        agents=agents,
        version=version,
        provider_limits=provider_limits,
    )
