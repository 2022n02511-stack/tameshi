
import json

import pytest

from skilltest.orchestration.analysis_manifest import (
    load_analysis_manifest,
)


def create_manifest(tmp_path, data):
    project = tmp_path / "project"
    project.mkdir()

    source = project / "example.py"
    source.write_text("print('hello')", encoding="utf-8")

    manifest = tmp_path / "agents.json"
    manifest.write_text(json.dumps(data), encoding="utf-8")

    return manifest, project, source


def valid_data():
    return {
        "project_root": "project",
        "parallel": 2,
        "shared_files": ["example.py"],
        "agents": [
            {
                "id": "reviewer",
                "provider": "groq",
                "model": "test-model",
                "task": "Review the code",
                "files": ["example.py"],
            }
        ],
    }


def test_load_valid_manifest(tmp_path):
    manifest, project, source = create_manifest(
        tmp_path,
        valid_data(),
    )

    result = load_analysis_manifest(manifest)

    assert result.project_root == project.resolve()
    assert result.parallel == 2
    assert result.shared_files == [source.resolve()]
    assert result.agents[0].id == "reviewer"
    assert result.agents[0].provider == "groq"
    assert result.agents[0].files == [source.resolve()]


def test_rejects_duplicate_agent_ids(tmp_path):
    data = valid_data()
    data["agents"].append(data["agents"][0].copy())

    manifest, _, _ = create_manifest(tmp_path, data)

    with pytest.raises(ValueError, match="Duplicate agent ID"):
        load_analysis_manifest(manifest)


def test_rejects_invalid_parallel(tmp_path):
    data = valid_data()
    data["parallel"] = 0

    manifest, _, _ = create_manifest(tmp_path, data)

    with pytest.raises(ValueError, match="parallel"):
        load_analysis_manifest(manifest)


def test_rejects_missing_file(tmp_path):
    data = valid_data()
    data["agents"][0]["files"] = ["missing.py"]

    manifest, _, _ = create_manifest(tmp_path, data)

    with pytest.raises(ValueError, match="does not exist"):
        load_analysis_manifest(manifest)


def test_rejects_path_outside_project(tmp_path):
    outside = tmp_path / "outside.py"
    outside.write_text("secret", encoding="utf-8")

    data = valid_data()
    data["agents"][0]["files"] = ["../outside.py"]

    manifest, _, _ = create_manifest(tmp_path, data)

    with pytest.raises(ValueError, match="escapes project root"):
        load_analysis_manifest(manifest)


def test_rejects_duplicate_or_empty_agent_list(tmp_path):
    data = valid_data()
    data["agents"] = []

    manifest, _, _ = create_manifest(tmp_path, data)

    with pytest.raises(ValueError, match="non-empty list"):
        load_analysis_manifest(manifest)

@pytest.mark.parametrize(
    "agent_id",
    [
        "../outside",
        "folder/agent",
        r"..\outside",
        ".",
        "..",
    ],
)
def test_rejects_unsafe_agent_ids(tmp_path, agent_id):
    data = valid_data()
    data["agents"][0]["id"] = agent_id

    manifest, _, _ = create_manifest(tmp_path, data)

    with pytest.raises(ValueError, match="Invalid agent ID"):
        load_analysis_manifest(manifest)