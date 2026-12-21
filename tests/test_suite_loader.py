import json

import pytest

from skilltest.suite_loader import hash_task, load_suite


def create_task(directory, task_id="example"):
    (directory / "setup").mkdir(parents=True)
    (directory / "tests").mkdir()

    manifest = {
        "id": task_id,
        "description": "Example task",
        "prompt": "Complete the task",
        "setup_dir": "setup",
        "tests_dir": "tests",
        "timeout_seconds": 30,
    }

    (directory / "task.json").write_text(json.dumps(manifest))
    (directory / "setup" / "starter.py").write_text("print('hello')")


def test_load_suite_discovers_tasks_in_sorted_order(tmp_path):
    create_task(tmp_path / "zebra", "zebra")
    create_task(tmp_path / "alpha", "alpha")

    tasks = load_suite(tmp_path)

    assert [item.task.id for item in tasks] == ["alpha", "zebra"]
    assert all(len(item.sha256) == 64 for item in tasks)


def test_load_suite_rejects_empty_suite(tmp_path):
    with pytest.raises(ValueError, match="No task directories"):
        load_suite(tmp_path)


def test_load_suite_rejects_duplicate_ids(tmp_path):
    create_task(tmp_path / "first", "duplicate")
    create_task(tmp_path / "second", "duplicate")

    with pytest.raises(ValueError, match="Duplicate task ID"):
        load_suite(tmp_path)


def test_load_suite_rejects_invalid_task(tmp_path):
    (tmp_path / "broken").mkdir()

    with pytest.raises(FileNotFoundError, match="Task manifest"):
        load_suite(tmp_path)


def test_load_suite_ignores_hidden_directories(tmp_path):
    create_task(tmp_path / "valid", "valid")
    (tmp_path / ".hidden").mkdir()

    tasks = load_suite(tmp_path)

    assert [item.task.id for item in tasks] == ["valid"]


def test_load_suite_rejects_symlinked_task_directory(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    create_task(outside, "outside")

    suite = tmp_path / "suite"
    suite.mkdir()
    (suite / "linked").symlink_to(outside, target_is_directory=True)

    with pytest.raises(ValueError, match="Symlinked task"):
        load_suite(suite)


def test_hash_task_changes_when_file_changes(tmp_path):
    task_dir = tmp_path / "task"
    create_task(task_dir)

    original = hash_task(task_dir)

    (task_dir / "setup" / "starter.py").write_text("print('changed')")

    changed = hash_task(task_dir)

    assert original != changed


def test_hash_task_is_deterministic(tmp_path):
    task_dir = tmp_path / "task"
    create_task(task_dir)

    assert hash_task(task_dir) == hash_task(task_dir)


def test_hash_task_rejects_nested_symlink(tmp_path):
    task_dir = tmp_path / "task"
    create_task(task_dir)

    outside = tmp_path / "external.py"
    outside.write_text("print('external')")

    (task_dir / "setup" / "linked.py").symlink_to(outside)

    with pytest.raises(ValueError, match="Symlinks are not allowed"):
        hash_task(task_dir)