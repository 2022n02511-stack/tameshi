
import json
from pathlib import Path

from skilltest.orchestration.agent_manifest import (
    AgentManifest,
    AgentSpec,
    require_string as _require_string,
    resolve_files as _resolve_files,
)


# Backward compatibility with the existing analysis architecture.
AnalysisAgentSpec = AgentSpec
AnalysisManifest = AgentManifest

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

        workspace_mode = _require_string(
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

        for dependency in depends_on:
            _require_string(
                dependency,
                f"{field_name}.depends_on entry",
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



def load_analysis_manifest(manifest_path):
    """Load a manifest supported by the read-only analysis runner."""
    manifest = load_agent_manifest(manifest_path)

    for agent in manifest.agents:
        if agent.permissions != "read_only":
            raise ValueError(
                f"Agent '{agent.id}' currently supports only "
                "'read_only' permissions in analysis."
            )

        if agent.workspace_mode != "isolated":
            raise ValueError(
                f"Agent '{agent.id}' currently supports only "
                "'isolated' workspaces in analysis."
            )

        if agent.depends_on:
            raise ValueError(
                f"Agent '{agent.id}' depends_on dependencies are not supported "
                "by the analysis runner yet."
            )

    return manifest
