import json

import pytest

from skilltest.orchestration.cli import initialize_agents_config
from skilltest.orchestration.analysis_manifest import (
    load_analysis_manifest,
)


def test_init_creates_valid_manifest(tmp_path):
    output = tmp_path / "agents.json"

    result = initialize_agents_config(output)

    assert result == output
    assert output.is_file()

    data = json.loads(output.read_text(encoding="utf-8"))

    assert data["version"] == 1
    assert data["agents"][0]["permissions"] == "read_only"
    assert data["agents"][0]["workspace"]["mode"] == "isolated"

    manifest = load_analysis_manifest(output)

    assert len(manifest.agents) == 1
    assert manifest.agents[0].files == [tmp_path.resolve()]


def test_init_supports_custom_output_path(tmp_path):
    output = tmp_path / "configs" / "my-agents.json"

    initialize_agents_config(output)

    assert output.is_file()


def test_init_does_not_overwrite_existing_file(tmp_path):
    output = tmp_path / "agents.json"
    output.write_text("existing content", encoding="utf-8")

    with pytest.raises(FileExistsError):
        initialize_agents_config(output)

    assert output.read_text(encoding="utf-8") == "existing content"


def test_init_force_overwrites_existing_file(tmp_path):
    output = tmp_path / "agents.json"
    output.write_text("existing content", encoding="utf-8")

    initialize_agents_config(output, force=True)

    data = json.loads(output.read_text(encoding="utf-8"))

    assert data["version"] == 1