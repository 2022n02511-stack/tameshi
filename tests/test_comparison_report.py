
from skilltest.comparison_report import build_comparison


def make_run(
    run_id,
    condition,
    success,
    duration,
    tokens,
):
    return {
        "run_id": run_id,
        "provider": "groq",
        "model": "test-model",
        "condition": condition,
        "agent_success": success,
        "evaluation_passed": success,
        "end_to_end_success": success,
        "agent_result": {
            "duration_seconds": duration,
        },
        "_total_tokens": tokens,
    }


def test_build_comparison_groups_runs_by_condition(tmp_path, monkeypatch):
    runs = {
        "run-1": make_run("run-1", "baseline", True, 2.0, 100),
        "run-2": make_run("run-2", "baseline", False, 4.0, 200),
        "run-3": make_run("run-3", "skill", True, 3.0, 150),
    }

    def fake_discover_archive(**kwargs):
        return {"runs": runs}

    monkeypatch.setattr(
        "skilltest.comparison_report.discover_archive",
        fake_discover_archive,
    )

    result = build_comparison(tmp_path)

    assert len(result) == 2

    baseline = next(
        item for item in result
        if item["condition"] == "baseline"
    )

    assert baseline["runs"] == 2
    assert baseline["successful"] == 1
    assert baseline["evaluated"] == 2
    assert baseline["success_rate"] == 0.5
    assert baseline["average_duration"] == 3.0
    assert baseline["average_tokens"] == 150


def test_build_comparison_handles_missing_metrics(tmp_path, monkeypatch):
    runs = {
        "run-1": {
            "provider": "groq",
            "model": "test-model",
            "condition": "baseline",
            "agent_result": {},
        }
    }

    monkeypatch.setattr(
        "skilltest.comparison_report.discover_archive",
        lambda **kwargs: {"runs": runs},
    )

    result = build_comparison(tmp_path)

    assert len(result) == 1
    assert result[0]["runs"] == 1
    assert result[0]["evaluated"] == 0
    assert result[0]["success_rate"] is None
    assert result[0]["average_duration"] is None
    assert result[0]["average_tokens"] is None


def test_build_comparison_uses_end_to_end_outcome(tmp_path, monkeypatch):
    runs = {
        "run-1": {
            "provider": "groq",
            "model": "test-model",
            "condition": "baseline",
            "agent_success": True,
            "evaluation_passed": False,
            "agent_result": {},
        }
    }

    monkeypatch.setattr(
        "skilltest.comparison_report.discover_archive",
        lambda **kwargs: {"runs": runs},
    )

    result = build_comparison(tmp_path)

    assert result[0]["successful"] == 0
    assert result[0]["evaluated"] == 1
    assert result[0]["success_rate"] == 0.0
