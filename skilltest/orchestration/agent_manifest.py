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
