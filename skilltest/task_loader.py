
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass
class BenchmarkTask:
    id: str
    description: str
    prompt: str
    task_dir: Path
    setup_dir: Path
    tests_dir: Path
    timeout_seconds: int


def resolve_task_directory(task_dir: Path, relative_path: str) -> Path:
    root = task_dir.resolve()
    target = (root / relative_path).resolve()

    if not target.is_relative_to(root):
        raise ValueError("Task paths cannot escape the task directory")

    if not target.is_dir():
        raise NotADirectoryError(relative_path)

    return target


def load_task(task_dir: Path) -> BenchmarkTask:
    task_dir = Path(task_dir).resolve()
    manifest_path = task_dir / "task.json"

    if not manifest_path.is_file():
        raise FileNotFoundError(
            f"Task manifest not found: {manifest_path}"
        )

    try:
        with manifest_path.open("r", encoding="utf-8") as file:
            data = json.load(file)

    except json.JSONDecodeError as error:
        raise ValueError(
            f"Invalid JSON in {manifest_path}: {error}"
        ) from error

    except UnicodeDecodeError as error:
        raise ValueError(
            f"Task manifest is not valid UTF-8: {manifest_path}"
        ) from error

    if not isinstance(data, dict):
        raise ValueError("Task manifest must contain a JSON object")

    required_fields = {
        "id",
        "description",
        "prompt",
        "setup_dir",
        "tests_dir",
        "timeout_seconds",
    }

    missing = required_fields - data.keys()

    if missing:
        raise ValueError(f"Missing task fields: {sorted(missing)}")

    for field in ("id", "description", "prompt", "setup_dir", "tests_dir"):
        if not isinstance(data[field], str) or not data[field].strip():
            raise ValueError(f"{field} must be a non-empty string")

    timeout = data["timeout_seconds"]

    if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout <= 0:
        raise ValueError("timeout_seconds must be a positive integer")

    setup_dir = resolve_task_directory(task_dir, data["setup_dir"])
    tests_dir = resolve_task_directory(task_dir, data["tests_dir"])

    return BenchmarkTask(
        id=data["id"],
        description=data["description"],
        prompt=data["prompt"],
        task_dir=task_dir,
        setup_dir=setup_dir,
        tests_dir=tests_dir,
        timeout_seconds=timeout,
    )
