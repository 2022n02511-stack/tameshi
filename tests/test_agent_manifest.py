import json

from skilltest.orchestration.analysis_manifest import load_agent_manifest


def create_manifest(tmp_path, agent_overrides):
    project = tmp_path / "project"
    project.mkdir()

    (project / "example.py").write_text(
        "print('hello')",
        encoding="utf-8",
    )

    agent = {
        "id": "coding-agent",
        "provider": "groq",
        "model": "test-model",
        "task": "Implement the requested changes",
        "files": ["example.py"],
        **agent_overrides,
    }

    data = {
        "version": 1,
        "project_root": "project",
        "execution": {"parallel": 2},
        "shared_files": [],
        "agents": [agent],
    }

    manifest = tmp_path / "agents.json"
    manifest.write_text(json.dumps(data), encoding="utf-8")

    return manifest


def test_accepts_read_write_permissions(tmp_path):
    manifest_path = create_manifest(
        tmp_path,
        {"permissions": "read_write"},
    )

    manifest = load_agent_manifest(manifest_path)

    assert manifest.agents[0].permissions == "read_write"


def test_accepts_shared_workspace(tmp_path):
    manifest_path = create_manifest(
        tmp_path,
        {"workspace": {"mode": "shared"}},
    )

    manifest = load_agent_manifest(manifest_path)

    assert manifest.agents[0].workspace_mode == "shared"


def test_accepts_dependencies(tmp_path):
    manifest_path = create_manifest(
        tmp_path,
        {"depends_on": ["another-agent"]},
    )

    manifest = load_agent_manifest(manifest_path)

    assert manifest.agents[0].depends_on == ["another-agent"]
