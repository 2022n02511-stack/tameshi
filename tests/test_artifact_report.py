
import json

import pytest

from skilltest.artifact_report import (
    find_experiment,
    find_run,
    load_json,
)


def test_find_experiment_rejects_path_traversal(tmp_path):
    runs_dir = tmp_path / "runs"
    outside = tmp_path / "outside"
    outside.mkdir()

    (outside / "experiment.json").write_text(
        json.dumps({"task_id": "outside"}),
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        find_experiment(runs_dir, "../outside")


def test_find_experiment_rejects_directory_symlink_escape(tmp_path):
    runs_dir = tmp_path / "runs"
    experiments_dir = runs_dir / "experiments"
    outside = tmp_path / "outside"

    experiments_dir.mkdir(parents=True)
    outside.mkdir()

    (outside / "experiment.json").write_text(
        json.dumps({"task_id": "outside"}),
        encoding="utf-8",
    )

    try:
        (experiments_dir / "linked").symlink_to(
            outside,
            target_is_directory=True,
        )
    except (OSError, NotImplementedError):
        pytest.skip("Directory symlinks are not supported")

    with pytest.raises(ValueError):
        find_experiment(runs_dir, "linked")


def test_find_run_rejects_result_symlink_escape(tmp_path):
    runs_dir = tmp_path / "runs"
    run_dir = runs_dir / "run-1"
    run_dir.mkdir(parents=True)

    outside = tmp_path / "outside.json"
    outside.write_text(
        json.dumps({"run_id": "run-1"}),
        encoding="utf-8",
    )

    try:
        (run_dir / "result.json").symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("File symlinks are not supported")

    with pytest.raises(ValueError):
        find_run(runs_dir, "run-1")


@pytest.mark.parametrize("payload", [
    [],
    ["unexpected"],
    "unexpected",
    123,
    None,
])
def test_load_json_returns_dict_for_non_object_json(tmp_path, payload):
    path = tmp_path / "data.json"
    path.write_text(json.dumps(payload), encoding="utf-8")

    assert load_json(path) == {}
