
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
