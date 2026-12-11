
import json
from types import SimpleNamespace

from skilltest.orchestration.analysis_manifest import (
    AnalysisAgentSpec,
    AnalysisManifest,
)
from skilltest.orchestration.analysis_runner import (
    run_analysis_agents,
)
from skilltest.orchestration.runner import ADAPTERS
import threading
import time
import skilltest.orchestration.analysis_runner as analysis_runner
from pathlib import Path

def make_manifest(tmp_path):
    project = tmp_path / "project"
    project.mkdir()

    source = project / "example.py"
    source.write_text("print('hello')", encoding="utf-8")

    agent = AnalysisAgentSpec(
        id="reviewer",
        provider="groq",
        model="test-model",
        task="Review the code",
        files=[source],
    )

    manifest = AnalysisManifest(
        project_root=project,
        parallel=1,
        shared_files=[],
        agents=[agent],
    )

    return manifest, source


def test_run_analysis_agent_success(monkeypatch, tmp_path):
    manifest, source = make_manifest(tmp_path)
    captured = {}

    class FakeAdapter:
        def __init__(self, **kwargs):
            captured["adapter_kwargs"] = kwargs

        def run(self, task):
            captured["task"] = task

            assert (task.workspace / "example.py").is_file()

            return SimpleNamespace(
                success=True,
                response="No issues found.",
                error=None,
                input_tokens=100,
                output_tokens=50,
                total_tokens=150,
                duration_seconds=1.5,
                tool_calls=[],
            )

    monkeypatch.setitem(ADAPTERS, "groq", FakeAdapter)

    result = run_analysis_agents(
        manifest,
        output_dir=tmp_path / "runs",
    )

    agent = result.agents[0]

    assert agent.status == "completed"
    assert agent.response == "No issues found."
    assert agent.error is None
    assert agent.input_tokens == 100
    assert agent.output_tokens == 50
    assert agent.total_tokens == 150

    assert captured["adapter_kwargs"] == {
        "model": "test-model",
        "max_tool_calls": 10,
        "tool_profile": "read_only",
    }

    assert "read-only code review" in captured["task"].prompt
    assert not captured["task"].workspace.exists()
    assert source.read_text(encoding="utf-8") == "print('hello')"

    result_file = (
        result.results_dir / "reviewer" / "result.json"
    )
    summary_file = result.results_dir / "summary.json"

    assert result_file.is_file()
    assert summary_file.is_file()

    saved_result = json.loads(result_file.read_text())
    saved_summary = json.loads(summary_file.read_text())

    assert saved_result["status"] == "completed"
    assert saved_result["response"] == "No issues found."
    assert saved_summary["completed"] == 1
    assert saved_summary["failed"] == 0
    assert saved_summary["schema_version"] == 1
    assert saved_summary["report_type"] == "analysis"
    assert saved_summary["status"] == "completed"
    assert saved_summary["run_id"] == result.run_id

    assert saved_summary["total_agents"] == 1
    assert saved_summary["success_rate"] == 100
    assert saved_summary["started_at"] is not None
    assert saved_summary["generated_at"] is not None
    assert saved_summary["total_duration_seconds"] >= 0

    assert saved_summary["input_tokens"] == 100
    assert saved_summary["output_tokens"] == 50
    assert saved_summary["total_tokens"] == 150

    saved_agent = saved_summary["agents"][0]

    assert saved_agent["agent_id"] == "reviewer"
    assert saved_agent["status"] == "completed"
    assert saved_agent["duration_seconds"] == 1.5
    assert saved_agent["input_tokens"] == 100
    assert saved_agent["output_tokens"] == 50
    assert saved_agent["total_tokens"] == 150
    assert saved_agent["error"] is None
    assert Path(saved_agent["result_file"]).is_file()


def test_run_analysis_agent_failure(monkeypatch, tmp_path):
    manifest, _ = make_manifest(tmp_path)

    class FakeAdapter:
        def __init__(self, **kwargs):
            pass

        def run(self, task):
            return SimpleNamespace(
                success=False,
                response="Review failed.",
                error="Provider error",
                failure_category="provider_api_error",
                input_tokens=10,
                output_tokens=5,
                total_tokens=15,
                duration_seconds=0.5,
                tool_calls=[],
            )

    monkeypatch.setitem(ADAPTERS, "groq", FakeAdapter)

    result = run_analysis_agents(
        manifest,
        output_dir=tmp_path / "runs",
    )

    agent = result.agents[0]

    assert agent.status == "failed"
    assert agent.response == "Review failed."
    assert agent.error == "Provider error"
    assert agent.failure_category == "provider_api_error"

    saved_result = json.loads(
        (result.results_dir / "reviewer" / "result.json").read_text()
    )
    assert saved_result["failure_category"] == "provider_api_error"

    summary = json.loads(
        (result.results_dir / "summary.json").read_text()
    )

    assert summary["completed"] == 0
    assert summary["failed"] == 1
    assert summary["status"] == "failed"
    assert summary["success_rate"] == 0
    assert summary["agents"][0]["error"] == "Provider error"
    assert summary["agents"][0]["failure_category"] == "provider_api_error"


def test_run_analysis_rejects_invalid_max_tool_calls(tmp_path):
    manifest, _ = make_manifest(tmp_path)

    try:
        run_analysis_agents(
            manifest,
            output_dir=tmp_path / "runs",
            max_tool_calls=-1,
        )
    except ValueError as error:
        assert "max_tool_calls" in str(error)
    else:
        raise AssertionError("Expected ValueError")

def test_provider_limit_uses_normalized_provider_name(
    monkeypatch, tmp_path
):
    manifest, source = make_manifest(tmp_path)

    second_agent = AnalysisAgentSpec(
        id="reviewer-two",
        provider="Groq",
        model="test-model",
        task="Review the code",
        files=[source],
    )

    manifest.agents[0].provider = "Groq"
    manifest.agents.append(second_agent)
    manifest.parallel = 2

    lock = threading.Lock()
    active = 0
    maximum_active = 0

    class FakeAdapter:
        def __init__(self, **kwargs):
            pass

        def run(self, task):
            nonlocal active, maximum_active

            with lock:
                active += 1
                maximum_active = max(maximum_active, active)

            time.sleep(0.1)

            with lock:
                active -= 1

            return SimpleNamespace(
                success=True,
                response="Review completed.",
                error=None,
                input_tokens=10,
                output_tokens=5,
                total_tokens=15,
                duration_seconds=0.1,
                tool_calls=[],
            )

    monkeypatch.setitem(ADAPTERS, "Groq", FakeAdapter)

    result = run_analysis_agents(
        manifest,
        output_dir=tmp_path / "runs",
        provider_limits={"groq": 1},
    )

    assert all(
        agent.status == "completed"
        for agent in result.agents
    )
    assert maximum_active == 1

def test_result_save_failure_preserves_agent_error(
    monkeypatch, tmp_path
):
    manifest, _ = make_manifest(tmp_path)

    class FakeAdapter:
        def __init__(self, **kwargs):
            pass

        def run(self, task):
            return SimpleNamespace(
                success=False,
                response="",
                error="Original provider error",
                input_tokens=10,
                output_tokens=5,
                total_tokens=15,
                duration_seconds=0.5,
                tool_calls=[],
            )

    def fail_save(results_dir, execution):
        raise OSError("Disk write failed")

    monkeypatch.setitem(ADAPTERS, "groq", FakeAdapter)
    monkeypatch.setattr(
        analysis_runner,
        "save_agent_result",
        fail_save,
    )

    result = run_analysis_agents(
        manifest,
        output_dir=tmp_path / "runs",
    )

    agent = result.agents[0]

    assert agent.status == "failed"
    assert "Original provider error" in agent.error
    assert "Disk write failed" in agent.error

def test_summary_save_failure_preserves_agent_results(
    monkeypatch, tmp_path
):
    manifest, _ = make_manifest(tmp_path)

    class FakeAdapter:
        def __init__(self, **kwargs):
            pass

        def run(self, task):
            return SimpleNamespace(
                success=True,
                response="Review completed.",
                error=None,
                input_tokens=10,
                output_tokens=5,
                total_tokens=15,
                duration_seconds=0.5,
                tool_calls=[],
            )

    def fail_summary(*args, **kwargs):
        raise OSError("Summary disk write failed")

    monkeypatch.setitem(ADAPTERS, "groq", FakeAdapter)
    monkeypatch.setattr(
        analysis_runner,
        "save_run_summary",
        fail_summary,
    )

    result = run_analysis_agents(
        manifest,
        output_dir=tmp_path / "runs",
    )

    assert result.agents[0].status == "completed"
    assert result.agents[0].response == "Review completed."
    assert result.summary_error == "Summary disk write failed"
    assert (
        result.results_dir / "reviewer" / "result.json"
    ).is_file()



def test_analysis_classifies_missing_api_key(monkeypatch, tmp_path):
    manifest, _ = make_manifest(tmp_path)

    class MissingKeyAdapter:
        def __init__(self, **kwargs):
            raise RuntimeError(
                "GROQ_API_KEY environment variable is not set"
            )

    monkeypatch.setitem(ADAPTERS, "groq", MissingKeyAdapter)

    result = run_analysis_agents(
        manifest,
        output_dir=tmp_path / "runs",
    )

    agent = result.agents[0]
    assert agent.status == "failed"
    assert agent.failure_category == "configuration_error"
    assert agent.error == "The provider or adapter configuration is invalid."

    saved = json.loads(
        (result.results_dir / "summary.json").read_text()
    )
    assert saved["agents"][0]["failure_category"] == "configuration_error"
