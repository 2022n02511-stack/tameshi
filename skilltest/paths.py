import os
import sys
from pathlib import Path


PACKAGE_DIR = Path(__file__).resolve().parent
RESOURCES_DIR = PACKAGE_DIR / "resources"


def get_resource_path(*parts: str) -> Path:
    """Return the path to a resource bundled with Tameshi."""
    return RESOURCES_DIR.joinpath(*parts)


def get_default_task_dir() -> Path:
    """Return the bundled hello_world task directory."""
    return get_resource_path("tasks", "hello_world")


def get_default_runs_dir() -> Path:
    """Return the platform-appropriate Tameshi data directory."""
    if os.name == "nt":
        base = Path(
            os.environ.get(
                "LOCALAPPDATA",
                Path.home() / "AppData" / "Local",
            )
        )
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(
            os.environ.get(
                "XDG_DATA_HOME",
                Path.home() / ".local" / "share",
            )
        )

    return base / "tameshi" / "runs"


def _resolve_resource_file(
    value: str | Path,
    resource_type: str,
    filename: str,
) -> Path:
    """Resolve a bundled resource name or a custom filesystem path."""
    path = Path(value).expanduser()

    if path.is_file():
        return path.resolve()

    bundled_path = get_resource_path(
        resource_type,
        str(value),
        filename,
    )

    if bundled_path.is_file():
        return bundled_path.resolve()

    raise FileNotFoundError(
        f"{resource_type[:-1].capitalize()} not found: {value}"
    )


def resolve_skill_path(value: str | Path) -> Path:
    """Resolve a built-in skill name or custom skill file."""
    return _resolve_resource_file(
        value,
        "skills",
        "SKILL.md",
    )


def resolve_control_path(value: str | Path) -> Path:
    """Resolve a built-in control name or custom control file."""
    path = Path(value).expanduser()

    if path.is_file():
        return path.resolve()

    bundled_directory = get_resource_path(
        "controls",
        str(value),
        "reference.md",
    )

    if bundled_directory.is_file():
        return bundled_directory.resolve()

    bundled_file = get_resource_path(
        "controls",
        f"{value}.md",
    )

    if bundled_file.is_file():
        return bundled_file.resolve()

    raise FileNotFoundError(f"Control not found: {value}")

def resolve_task_path(value: str | Path) -> Path:
    """Resolve a built-in task name or custom task directory."""
    path = Path(value).expanduser()

    if path.is_dir():
        return path.resolve()

    bundled_path = get_resource_path("tasks", str(value))

    if bundled_path.is_dir():
        return bundled_path.resolve()

    raise FileNotFoundError(f"Task not found: {value}")