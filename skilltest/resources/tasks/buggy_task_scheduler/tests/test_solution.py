import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(os.environ["SKILLTEST_WORKSPACE"])))

from task_scheduler import schedule_tasks


def test_orders_simple_dependency_chain():
    tasks = ["deploy", "build", "test"]
    dependencies = {
        "deploy": ["test"],
        "test": ["build"],
    }

    assert schedule_tasks(tasks, dependencies) == [
        "build",
        "test",
        "deploy",
    ]


def test_preserves_input_order_when_tasks_are_independent():
    tasks = ["cleanup", "build", "deploy"]
    assert schedule_tasks(tasks, {}) == tasks


def test_respects_multiple_dependencies():
    tasks = ["deploy", "frontend", "backend", "package"]
    dependencies = {
        "deploy": ["frontend", "backend"],
        "frontend": ["package"],
        "backend": ["package"],
    }

    result = schedule_tasks(tasks, dependencies)

    assert result.index("package") < result.index("frontend")
    assert result.index("package") < result.index("backend")
    assert result.index("frontend") < result.index("deploy")
    assert result.index("backend") < result.index("deploy")


def test_preserves_order_among_simultaneously_eligible_tasks():
    tasks = ["c", "b", "a", "d"]
    dependencies = {
        "d": ["c", "b"],
    }

    assert schedule_tasks(tasks, dependencies) == ["c", "b", "a", "d"]


def test_handles_empty_tasks():
    assert schedule_tasks([], {}) == []


def test_handles_tasks_without_dependencies():
    tasks = ["a", "b", "c"]
    assert schedule_tasks(tasks, {"a": [], "b": [], "c": []}) == tasks


def test_rejects_duplicate_tasks():
    with pytest.raises(ValueError):
        schedule_tasks(["build", "test", "build"], {})


def test_rejects_unknown_dependency():
    with pytest.raises(ValueError):
        schedule_tasks(
            ["build", "deploy"],
            {"deploy": ["missing"]},
        )


def test_rejects_dependency_for_unknown_task():
    with pytest.raises(ValueError):
        schedule_tasks(
            ["build"],
            {"missing": ["build"]},
        )


def test_rejects_direct_circular_dependency():
    with pytest.raises(ValueError):
        schedule_tasks(
            ["build"],
            {"build": ["build"]},
        )


def test_rejects_indirect_circular_dependency():
    with pytest.raises(ValueError):
        schedule_tasks(
            ["a", "b", "c"],
            {
                "a": ["c"],
                "b": ["a"],
                "c": ["b"],
            },
        )


def test_does_not_modify_tasks():
    tasks = ["deploy", "build", "test"]
    original = tasks.copy()

    schedule_tasks(tasks, {"deploy": ["test"], "test": ["build"]})

    assert tasks == original


def test_does_not_modify_dependencies():
    dependencies = {
        "deploy": ["test"],
        "test": ["build"],
    }
    original = {
        "deploy": ["test"],
        "test": ["build"],
    }

    schedule_tasks(["deploy", "build", "test"], dependencies)

    assert dependencies == original


@pytest.mark.parametrize("invalid", [None, "tasks", 42, {}])
def test_rejects_invalid_tasks_argument(invalid):
    with pytest.raises(TypeError):
        schedule_tasks(invalid, {})


@pytest.mark.parametrize("invalid", [None, [], "dependencies", 42])
def test_rejects_invalid_dependencies_argument(invalid):
    with pytest.raises(TypeError):
        schedule_tasks(["build"], invalid)