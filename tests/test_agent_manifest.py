import json
import pytest
from skilltest.orchestration.agent_manifest import load_agent_manifest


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
    add_second_agent(manifest_path)

    manifest = load_agent_manifest(manifest_path)

    assert manifest.agents[0].depends_on == ["another-agent"]


def add_second_agent(manifest_path):
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    data["agents"].append({
        "id": "another-agent",
        "provider": "groq",
        "model": "test-model",
        "task": "Review implementation",
        "files": ["example.py"],
    })
    manifest_path.write_text(json.dumps(data), encoding="utf-8")


def test_accepts_valid_dependency(tmp_path):
    manifest_path = create_manifest(tmp_path, {})
    add_second_agent(manifest_path)

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    data["agents"][0]["depends_on"] = ["another-agent"]
    manifest_path.write_text(json.dumps(data), encoding="utf-8")

    manifest = load_agent_manifest(manifest_path)

    assert manifest.agents[0].depends_on == ["another-agent"]


def test_rejects_unknown_dependency(tmp_path):
    manifest_path = create_manifest(
        tmp_path,
        {"depends_on": ["missing-agent"]},
    )


    with pytest.raises(ValueError, match="unknown agent"):
        load_agent_manifest(manifest_path)


def test_rejects_self_dependency(tmp_path):
    manifest_path = create_manifest(
        tmp_path,
        {"depends_on": ["coding-agent"]},
    )


    with pytest.raises(ValueError, match="cannot depend on itself"):
        load_agent_manifest(manifest_path)


def test_rejects_duplicate_dependencies(tmp_path):
    manifest_path = create_manifest(
        tmp_path,
        {"depends_on": ["another-agent", "another-agent"]},
    )
    add_second_agent(manifest_path)


    with pytest.raises(ValueError, match="duplicate dependencies"):
        load_agent_manifest(manifest_path)

def set_dependencies(manifest_path, dependencies):
    data = json.loads(manifest_path.read_text(encoding="utf-8"))

    for agent in data["agents"]:
        agent["depends_on"] = dependencies.get(agent["id"], [])

    manifest_path.write_text(json.dumps(data), encoding="utf-8")


def add_agents(manifest_path, agent_ids):
    data = json.loads(manifest_path.read_text(encoding="utf-8"))

    for agent_id in agent_ids:
        data["agents"].append({
            "id": agent_id,
            "provider": "groq",
            "model": "test-model",
            "task": f"Task for {agent_id}",
            "files": ["example.py"],
        })

    manifest_path.write_text(json.dumps(data), encoding="utf-8")


def test_accepts_dependency_chain(tmp_path):
    manifest_path = create_manifest(tmp_path, {})
    add_agents(manifest_path, ["agent-b", "agent-c"])

    set_dependencies(manifest_path, {
        "coding-agent": ["agent-b"],
        "agent-b": ["agent-c"],
    })

    manifest = load_agent_manifest(manifest_path)

    assert manifest.agents[0].depends_on == ["agent-b"]
    assert manifest.agents[1].depends_on == ["agent-c"]


def test_rejects_direct_dependency_cycle(tmp_path):
    manifest_path = create_manifest(tmp_path, {})
    add_second_agent(manifest_path)

    set_dependencies(manifest_path, {
        "coding-agent": ["another-agent"],
        "another-agent": ["coding-agent"],
    })


    with pytest.raises(ValueError, match="Circular dependency"):
        load_agent_manifest(manifest_path)


def test_rejects_indirect_dependency_cycle(tmp_path):
    manifest_path = create_manifest(tmp_path, {})
    add_agents(manifest_path, ["agent-b", "agent-c"])

    set_dependencies(manifest_path, {
        "coding-agent": ["agent-b"],
        "agent-b": ["agent-c"],
        "agent-c": ["coding-agent"],
    })


    with pytest.raises(ValueError, match="Circular dependency"):
        load_agent_manifest(manifest_path)


def test_rejects_invalid_permissions(tmp_path):
    manifest_path = create_manifest(
        tmp_path,
        {"permissions": "admin"},
    )


    with pytest.raises(ValueError, match="Invalid permissions"):
        load_agent_manifest(manifest_path)


def test_rejects_invalid_workspace_mode(tmp_path):
    manifest_path = create_manifest(
        tmp_path,
        {"workspace": {"mode": "global"}},
    )


    with pytest.raises(ValueError, match="Invalid workspace mode"):
        load_agent_manifest(manifest_path)

def test_rejects_duplicate_provider_limits_after_normalization(tmp_path):
    manifest_path = create_manifest(tmp_path, {})

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    data["execution"]["provider_limits"] = {
        "Groq": 2,
        "groq": 5,
    }
    manifest_path.write_text(json.dumps(data), encoding="utf-8")


    with pytest.raises(ValueError, match="Duplicate provider limit"):
        load_agent_manifest(manifest_path)

def test_normalizes_dependency_ids(tmp_path):
    manifest_path = create_manifest(
        tmp_path,
        {"depends_on": [" another-agent "]},
    )
    add_second_agent(manifest_path)

    manifest = load_agent_manifest(manifest_path)

    assert manifest.agents[0].depends_on == ["another-agent"]


def test_normalizes_provider_names(tmp_path):
    manifest_path = create_manifest(
        tmp_path,
        {"provider": "GROQ"},
    )

    manifest = load_agent_manifest(manifest_path)

    assert manifest.agents[0].provider == "groq"