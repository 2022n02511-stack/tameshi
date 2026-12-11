from pathlib import Path

import pytest

from skilltest.paths import (
    get_default_runs_dir,
    get_default_task_dir,
    resolve_control_path,
    resolve_skill_path,
    resolve_task_path,

)


def test_default_task_dir_exists():
    task_dir = get_default_task_dir()

    assert task_dir.is_dir()
    assert (task_dir / "task.json").is_file()


def test_default_runs_dir():
    assert get_default_runs_dir().name == "runs"
    assert get_default_runs_dir().parent.name == "tameshi"


@pytest.mark.parametrize(
    ("name", "expected_file"),
    [
        ("python", "SKILL.md"),
        ("python-debugging", "SKILL.md"),
        ("transaction-processing", "SKILL.md"),
    ],
)
def test_resolve_builtin_skills(name, expected_file):
    path = resolve_skill_path(name)

    assert path.is_file()
    assert path.name == expected_file
    assert path.parent.name == name


@pytest.mark.parametrize(
    ("name", "expected_file"),
    [
        ("python", "reference.md"),
        ("python-debugging", "reference.md"),
        ("python-reference", "python-reference.md"),
    ],
)
def test_resolve_builtin_controls(name, expected_file):
    path = resolve_control_path(name)

    assert path.is_file()
    assert path.name == expected_file
    if name == "python-reference":
        assert path.parent.name == "controls"
    else:
        assert path.parent.name == name


def test_resolve_custom_skill_path(tmp_path):
    skill_file = tmp_path / "SKILL.md"
    skill_file.write_text("# Custom skill", encoding="utf-8")

    assert resolve_skill_path(skill_file) == skill_file.resolve()


def test_resolve_custom_control_path(tmp_path):
    control_file = tmp_path / "reference.md"
    control_file.write_text("# Custom control", encoding="utf-8")

    assert resolve_control_path(control_file) == control_file.resolve()


def test_missing_skill_raises_file_not_found():
    with pytest.raises(FileNotFoundError, match="Skill not found"):
        resolve_skill_path("missing-skill")


def test_missing_control_raises_file_not_found():
    with pytest.raises(FileNotFoundError, match="Control not found"):
        resolve_control_path("missing-control")

@pytest.mark.parametrize(
    "name",
    [
        "hello_world",
        "buggy_calculator",
        "buggy_transaction_processor",
    ],
)
def test_resolve_builtin_tasks(name):
    path = resolve_task_path(name)

    assert path.is_dir()
    assert path.name == name
    assert (path / "task.json").is_file()


def test_resolve_custom_task_path(tmp_path):
    task_dir = tmp_path / "custom_task"
    task_dir.mkdir()
    (task_dir / "task.json").write_text("{}", encoding="utf-8")

    assert resolve_task_path(task_dir) == task_dir.resolve()


def test_missing_task_raises_file_not_found():
    with pytest.raises(FileNotFoundError, match="Task not found"):
        resolve_task_path("missing-task")