
from pathlib import Path

import pytest

from skilltest.orchestration.analysis_workspace import (
    create_agent_workspace,
)


def test_copies_agent_files(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    source = project / "example.py"
    source.write_text("print('hello')", encoding="utf-8")

    workspace = create_agent_workspace(
        project,
        tmp_path / "workspaces",
        "agent-1",
        [source],
    )

    copied = workspace / "example.py"

    assert copied.exists()
    assert copied.read_text(encoding="utf-8") == "print('hello')"

    # Original remains unchanged.
    assert source.read_text(encoding="utf-8") == "print('hello')"


def test_copies_shared_and_agent_files(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    shared = project / "README.md"
    shared.write_text("Shared context", encoding="utf-8")

    assigned = project / "main.py"
    assigned.write_text("print('main')", encoding="utf-8")

    workspace = create_agent_workspace(
        project,
        tmp_path / "workspaces",
        "agent-1",
        [assigned],
        [shared],
    )

    assert (workspace / "README.md").exists()
    assert (workspace / "main.py").exists()


def test_rejects_file_outside_project(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    outside = tmp_path / "outside.py"
    outside.write_text("secret", encoding="utf-8")

    with pytest.raises(ValueError, match="escapes project root"):
        create_agent_workspace(
            project,
            tmp_path / "workspaces",
            "agent-1",
            [outside],
        )


def test_rejects_existing_workspace(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    source = project / "example.py"
    source.write_text("hello", encoding="utf-8")

    workspace_root = tmp_path / "workspaces"
    existing = workspace_root / "agent-1"
    existing.mkdir(parents=True)

    with pytest.raises(ValueError, match="already exists"):
        create_agent_workspace(
            project,
            workspace_root,
            "agent-1",
            [source],
        )
