
import csv
import json

import pytest
from skilltest.orchestration.analysis_report_export import (
    build_analysis_text_report,
    export_analysis_csv,
    export_analysis_html,
    export_analysis_json,
    export_analysis_txt,
    load_analysis_report,
)


@pytest.fixture
def analysis_report(tmp_path):

    reviewer_result = tmp_path / "reviewer" / "result.json"
    reviewer_result.parent.mkdir()
    reviewer_result.write_text(
        json.dumps({
            "response": "Review completed successfully.",
            "tool_calls": [
                {
                    "name": "read_file",
                    "arguments": {"path": "main.py"},
                    "result": "File contents",
                },
                {
                    "name": "search",
                    "arguments": {"query": "TODO"},
                    "result": "No matches",
                },
            ],
        }),
        encoding="utf-8",
    )

    analyst_result = tmp_path / "analyst" / "result.json"
    analyst_result.parent.mkdir()
    analyst_result.write_text(
        json.dumps({
            "response": None,
            "tool_calls": [],
        }),
        encoding="utf-8",
    )

    report = {
        "schema_version": 1,
        "report_type": "analysis",
        "run_id": "analysis-123",
        "status": "partial",
        "started_at": "2026-12-07T10:00:00+00:00",
        "generated_at": "2026-12-07T10:00:05+00:00",
        "total_agents": 2,
        "completed": 1,
        "failed": 1,
        "success_rate": 50.0,
        "total_duration_seconds": 5.0,
        "input_tokens": 100,
        "output_tokens": 50,
        "total_tokens": 150,
        "agents": [
            {
                "agent_id": "reviewer",
                "provider": "groq",
                "model": "model-a",
                "status": "completed",
                "duration_seconds": 2.0,
                "input_tokens": 60,
                "output_tokens": 30,
                "total_tokens": 90,
                "error": None,
                "result_file": str(reviewer_result),
                "failure_category": None
            },
            {
                "agent_id": "analyst",
                "provider": "openai",
                "model": "model-b",
                "status": "failed",
                "duration_seconds": 3.0,
                "input_tokens": None,
                "output_tokens": None,
                "total_tokens": None,
                "error": "Request failed",
                "result_file": str(analyst_result),
                "failure_category": "provider_api_error",
            },
        ],
    }

    path = tmp_path / "summary.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    return path, report


def test_load_analysis_report(analysis_report):
    path, expected = analysis_report

    assert load_analysis_report(path) == expected


def test_reject_wrong_report_type(tmp_path):
    path = tmp_path / "report.json"
    path.write_text(
        json.dumps({"report_type": "orchestration"}),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Not an analysis report"):
        load_analysis_report(path)


def test_export_analysis_json(analysis_report):
    path, expected = analysis_report

    output = export_analysis_json(path)

    assert output.is_file()

    exported = json.loads(output.read_text(encoding="utf-8"))

    expected = json.loads(json.dumps(expected))
    expected["agents"][0]["response"] = (
        "Review completed successfully."
    )
    expected["agents"][0]["tool_calls"] = [
        {
            "name": "read_file",
            "arguments": {"path": "main.py"},
            "result": "File contents",
        },
        {
            "name": "search",
            "arguments": {"query": "TODO"},
            "result": "No matches",
        },
    ]
    expected["agents"][1]["response"] = None
    expected["agents"][1]["tool_calls"] = []

    assert exported == expected
    assert exported["agents"][1]["failure_category"] == (
        "provider_api_error"
    )

def test_export_analysis_json_includes_agent_details(analysis_report):
    path, _ = analysis_report

    output = export_analysis_json(path)
    exported = json.loads(output.read_text(encoding="utf-8"))

    reviewer = exported["agents"][0]

    assert reviewer["response"] == "Review completed successfully."
    assert len(reviewer["tool_calls"]) == 2
    assert reviewer["tool_calls"][0]["name"] == "read_file"


def test_export_analysis_json_handles_missing_agent_result(
    analysis_report,
):
    path, report = analysis_report

    report["agents"][0]["result_file"] = str(
        path.parent / "missing" / "result.json"
    )
    path.write_text(json.dumps(report), encoding="utf-8")

    output = export_analysis_json(path)
    exported = json.loads(output.read_text(encoding="utf-8"))

    reviewer = exported["agents"][0]

    assert reviewer.get("response") is None
    assert reviewer.get("tool_calls") == []

def test_build_analysis_text_report(analysis_report):
    _, report = analysis_report

    text = build_analysis_text_report(report)

    assert "TAMESHI ANALYSIS REPORT" in text
    assert "analysis-123" in text
    assert "reviewer" in text
    assert "analyst" in text
    assert "Request failed" in text
    assert "Input tokens: —" in text


def test_export_analysis_txt(analysis_report):
    path, _ = analysis_report

    output = export_analysis_txt(path)

    assert output.is_file()
    assert "TAMESHI ANALYSIS REPORT" in output.read_text()
    assert "Failure category: provider_api_error" in output.read_text()



def test_export_analysis_csv(analysis_report):
    path, report = analysis_report

    output = export_analysis_csv(path)

    with output.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))

    assert len(rows) == 2
    assert rows[0]["run_id"] == "analysis-123"
    assert rows[0]["agent_id"] == "reviewer"
    assert rows[0]["input_tokens"] == "60"
    assert rows[1]["agent_id"] == "analyst"
    assert rows[1]["input_tokens"] == ""
    assert rows[1]["error"] == "Request failed"
    assert rows[1]["failure_category"] == "provider_api_error"
    assert rows[0]["response"] == "Review completed successfully."

    tool_calls = json.loads(rows[0]["tool_calls"])
    assert len(tool_calls) == 2
    assert tool_calls[0]["name"] == "read_file"

    assert rows[1]["response"] == ""
    assert json.loads(rows[1]["tool_calls"]) == []



def test_export_analysis_to_custom_path(analysis_report, tmp_path):
    path, _ = analysis_report
    custom = tmp_path / "exports" / "custom.json"

    output = export_analysis_json(path, custom)

    assert output == custom
    assert output.is_file()


def test_export_analysis_html(analysis_report):
    path, report = analysis_report

    output = export_analysis_html(path)

    assert output.is_file()
    html = output.read_text(encoding="utf-8")

    assert "Tameshi Analysis Report" in html
    assert "analysis-report.json" in html                 # was "Analysis ledger"
    assert "analysis-123" in html
    assert "reviewer" in html
    assert "analyst" in html
    assert "reviewer/result.json" in html
    assert "Request failed" in html
    assert "download json" in html                        # was "Download JSON"
    assert 'JSON.stringify(data, null, 2)' in html
    assert "provider_api_error" in html
    assert "Failure category" in html
    assert "Response" in html
    assert "Tool calls" in html
    assert "Review completed successfully." in html
    assert "read_file" in html

def test_export_analysis_html_custom_path(analysis_report, tmp_path):
    path, _ = analysis_report
    custom = tmp_path / "exports" / "analysis.html"

    output = export_analysis_html(path, custom)

    assert output == custom
    assert output.is_file()
    assert "Tameshi Analysis Report" in output.read_text(
        encoding="utf-8"
    )
