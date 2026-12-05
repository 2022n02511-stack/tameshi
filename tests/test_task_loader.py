
import json

import pytest

from skilltest.task_loader import load_task
from skilltest.paths import get_default_task_dir


def test_load_task():
    task = load_task(get_default_task_dir())

    assert task.id == "hello_world"
    assert task.timeout_seconds == 30
    assert task.setup_dir.is_dir()
    assert task.tests_dir.is_dir()
    assert "greet()" in task.prompt


def test_missing_manifest(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_task(tmp_path)


def test_invalid_timeout(tmp_path):
    (tmp_path / "setup").mkdir()
    (tmp_path / "tests").mkdir()

    manifest = {
        "id": "invalid",
        "description": "Invalid task",
        "prompt": "Do something",
        "setup_dir": "setup",
        "tests_dir": "tests",
        "timeout_seconds": -1
    }

    (tmp_path / "task.json").write_text(json.dumps(manifest))

    with pytest.raises(ValueError):
        load_task(tmp_path)


def test_path_traversal_rejected(tmp_path):
    (tmp_path / "tests").mkdir()

    manifest = {
        "id": "unsafe",
        "description": "Unsafe task",
        "prompt": "Do something",
        "setup_dir": "../",
        "tests_dir": "tests",
        "timeout_seconds": 30
    }

    (tmp_path / "task.json").write_text(json.dumps(manifest))

    with pytest.raises(ValueError):
        load_task(tmp_path)
