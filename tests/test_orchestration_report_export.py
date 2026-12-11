import csv
import json

from skilltest.orchestration.report_export import (
    export_orchestration_csv,
    export_orchestration_html,
    export_orchestration_json,
    export_orchestration_txt,
)


def make_report(tmp_path):
    report = {
        "schema_version": 1,
        "report_type": "orchestration",
        "orchestration_id": "orch-export-test",
        "mode": "same_task",
        "summary": {
            "total_agents": 2,
            "completed": 1,
            "failed": 1,
            "other": 0,
            "success_rate": 50,
            "total_duration_seconds": 8,
            "input_tokens": 100,
            "output_tokens": 50,
            "total_tokens": 150,
        },
        "agents": [
            {
                "agent_id": "agent-1",
                "provider": "groq",
                "model": "model-a",
                "task_id": "hello_world",
                "status": "completed",
                "duration_seconds": 3,
                "error": None,
                "tokens": {
                    "input": 60,
                    "output": 40,
                    "total": 100,
                },
                "benchmark_result": {"run_id": "run-1"},
                "failure_category": None,
            },
            {
                "agent_id": "agent-2",
                "provider": "openai",
                "model": "model-b",
                "task_id": "hello_world",
                "status": "failed",
                "duration_seconds": 5,
                "error": "Provider unavailable",
                "tokens": {
                    "input": 40,
                    "output": 10,
                    "total": 50,
                },
                "benchmark_result": None,
                "failure_category": "connection_error",
            },
        ],
    }

    source = tmp_path / "report.json"
    source.write_text(json.dumps(report), encoding="utf-8")
    return source


def test_export_json(tmp_path):
    source = make_report(tmp_path)

    output = export_orchestration_json(source)

    assert output.is_file()
    assert output.name == "report.export.json"

    exported = json.loads(output.read_text(encoding="utf-8"))
    assert exported["orchestration_id"] == "orch-export-test"
    assert exported["summary"]["failed"] == 1
    assert exported["agents"][1]["failure_category"] == "connection_error"



def test_export_txt_includes_summary_and_failures(tmp_path):
    source = make_report(tmp_path)

    output = export_orchestration_txt(source)
    content = output.read_text(encoding="utf-8")

    assert "TAMESHI ORCHESTRATION REPORT" in content
    assert "orch-export-test" in content
    assert "agent-1" in content
    assert "agent-2" in content
    assert "Provider unavailable" in content
    assert "Total tokens: 150" in content
    assert "Failure category: connection_error" in content



def test_export_csv_includes_each_agent(tmp_path):
    source = make_report(tmp_path)

    output = export_orchestration_csv(source)

    with output.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))

    assert len(rows) == 2
    assert rows[0]["agent_id"] == "agent-1"
    assert rows[1]["agent_id"] == "agent-2"
    assert rows[1]["status"] == "failed"
    assert rows[1]["error"] == "Provider unavailable"
    assert rows[0]["summary_total_tokens"] == "150"
    assert rows[1]["failure_category"] == "connection_error"



def test_export_html_safely_embeds_untrusted_content(tmp_path):
    source = make_report(tmp_path)

    report = json.loads(source.read_text(encoding="utf-8"))
    malicious = "<script>alert('x')</script>"
    report["agents"][0]["model"] = malicious

    source.write_text(json.dumps(report), encoding="utf-8")

    output = export_orchestration_html(source)
    content = output.read_text(encoding="utf-8")

    assert "Tameshi Orchestration Report" in content

    # Embedded JSON must not contain raw HTML-significant characters.
    assert "<script>alert('x')</script>" not in content
    assert "\\u003cscript\\u003e" in content
    assert "\\u003c/script\\u003e" in content

    # The report still contains the original data in escaped JSON form.
    assert "Provider unavailable" in content
    assert 'id="report-data"' in content
    assert "connection_error" in content
    assert "Failure category" in content


def test_export_rejects_non_orchestration_report(tmp_path):
    source = tmp_path / "wrong.json"
    source.write_text(
        json.dumps({"report_type": "analysis"}),
        encoding="utf-8",
    )

    try:
        export_orchestration_txt(source)
    except ValueError as error:
        assert "Not an orchestration report" in str(error)
    else:
        raise AssertionError("Expected ValueError")