import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from skilltest.task_loader import BenchmarkTask, load_task


@dataclass(frozen=True)
class SuiteTask:
    task: BenchmarkTask
    sha256: str


def hash_task(task_dir: Path) -> str:
    """Hash all task files using sorted relative paths and file contents."""
    task_dir = Path(task_dir)

    if task_dir.is_symlink():
        raise ValueError(f"Symlinked task directories are not allowed: {task_dir}")

    task_dir = task_dir.resolve()
    digest = hashlib.sha256()

    for root, directories, filenames in os.walk(
        task_dir,
        topdown=True,
        followlinks=False,
    ):
        root_path = Path(root)

        for name in directories + filenames:
            path = root_path / name

            if path.is_symlink():
                raise ValueError(
                    f"Symlinks are not allowed inside tasks: {path}"
                )

        directories.sort()
        filenames.sort()

        for filename in filenames:
            path = root_path / filename
            relative_path = path.relative_to(task_dir).as_posix()

            if not path.is_file():
                raise ValueError(f"Unsupported task entry: {path}")

            relative_bytes = relative_path.encode("utf-8")
            content = path.read_bytes()

            digest.update(len(relative_bytes).to_bytes(8, "big"))
            digest.update(relative_bytes)
            digest.update(len(content).to_bytes(8, "big"))
            digest.update(content)

    return digest.hexdigest()


def load_suite(suite_dir: Path) -> list[SuiteTask]:
    """Load and validate all immediate task directories in a suite."""
    suite_dir = Path(suite_dir)

    if suite_dir.is_symlink():
        raise ValueError("Suite directory cannot be a symlink")

    suite_dir = suite_dir.resolve()

    if not suite_dir.is_dir():
        raise NotADirectoryError(suite_dir)

    task_directories = sorted(
        (
            path
            for path in suite_dir.iterdir()
            if path.name and not path.name.startswith(".")
            and path.is_dir()
        ),
        key=lambda path: path.name,
    )

    if not task_directories:
        raise ValueError(f"No task directories found in suite: {suite_dir}")

    suite_tasks = []
    task_ids = set()

    for directory in task_directories:
        if directory.is_symlink():
            raise ValueError(
                f"Symlinked task directories are not allowed: {directory}"
            )

        task = load_task(directory)

        if task.id in task_ids:
            raise ValueError(f"Duplicate task ID in suite: {task.id}")

        task_ids.add(task.id)

        suite_tasks.append(
            SuiteTask(
                task=task,
                sha256=hash_task(directory),
            )
        )

    return suite_tasks