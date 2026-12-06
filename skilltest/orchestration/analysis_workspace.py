
import shutil
from pathlib import Path


def create_agent_workspace(
    project_root: Path,
    workspace_root: Path,
    agent_id: str,
    files: list[Path],
    shared_files: list[Path] | None = None,
) -> Path:
    project_root = project_root.resolve()
    workspace_root = workspace_root.resolve()

    workspace = workspace_root / agent_id

    if workspace.exists():
        raise ValueError(
            f"Agent workspace already exists: {workspace}"
        )

    workspace.mkdir(parents=True)

    selected_files = list(shared_files or []) + list(files)

    try:
        for source in selected_files:
            source = source.resolve()

            if not source.is_relative_to(project_root):
                raise ValueError(
                    f"File escapes project root: {source}"
                )

            if not source.exists():
                raise ValueError(
                    f"Source path does not exist: {source}"
                )

            relative_path = source.relative_to(project_root)
            destination = workspace / relative_path

            if source.is_dir():
                shutil.copytree(
                    source,
                    destination,
                    dirs_exist_ok=True,
                    symlinks=False,
                    ignore=shutil.ignore_patterns(
                        ".git",
                        ".venv",
                        "__pycache__",
                        ".pytest_cache",
                        "*.pyc",
                    ),
                )
            elif source.is_file():
                destination.parent.mkdir(
                    parents=True,
                    exist_ok=True,
                )
                shutil.copy2(source, destination)
            else:
                raise ValueError(
                    f"Unsupported source path: {source}"
                )

    except Exception:
        shutil.rmtree(workspace, ignore_errors=True)
        raise

    return workspace
