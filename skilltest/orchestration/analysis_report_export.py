
import csv
import json
from pathlib import Path
import tempfile

from skilltest.orchestration.report_export import (
    export_orchestration_html,
)


def load_analysis_report(report_path):
    report_path = Path(report_path).expanduser()

    with report_path.open("r", encoding="utf-8") as file:
        report = json.load(file)

    if report.get("report_type") != "analysis":
        raise ValueError(
            f"Not an analysis report: {report_path}"
        )

    return report


def _output_path(report_path, output_format, output_path=None):
    if output_path is not None:
        path = Path(output_path).expanduser()
    else:
        path = Path(report_path).expanduser().with_name(
            f"{Path(report_path).stem}.export.{output_format}"
        )

    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def export_analysis_json(report_path, output_path=None):
    report = load_analysis_report(report_path)
    output = _output_path(report_path, "json", output_path)

    with output.open("w", encoding="utf-8") as file:
        json.dump(report, file, indent=2, ensure_ascii=False)
        file.write("\n")

    return output


def build_analysis_text_report(report):
    agents = report.get("agents", [])

    lines = [
        "TAMESHI ANALYSIS REPORT",
        "=" * 32,
        f"Run ID: {report.get('run_id', '')}",
        f"Status: {report.get('status', '')}",
        f"Started: {report.get('started_at', '')}",
        f"Generated: {report.get('generated_at', '')}",
        "",
        "SUMMARY",
        "-" * 32,
        f"Total agents: {report.get('total_agents', len(agents))}",
        f"Completed: {report.get('completed', 0)}",
        f"Failed: {report.get('failed', 0)}",
        f"Success rate: {report.get('success_rate', 0):.1f}%",
        (
            "Total duration: "
            f"{report.get('total_duration_seconds', 0):.2f}s"
            if report.get("total_duration_seconds") is not None
            else "Total duration: unavailable"
        ),
        f"Input tokens: {report.get('input_tokens', '—')}",
        f"Output tokens: {report.get('output_tokens', '—')}",
        f"Total tokens: {report.get('total_tokens', '—')}",
        "",
        "AGENT RESULTS",
        "-" * 32,
    ]

    for agent in agents:
        lines.extend([
            "",
            f"Agent: {agent.get('agent_id', '')}",
            f"Provider: {agent.get('provider', '')}",
            f"Model: {agent.get('model', '')}",
            f"Status: {agent.get('status', '')}",
            (
                f"Duration: {agent['duration_seconds']:.2f}s"
                if agent.get("duration_seconds") is not None
                else "Duration: unavailable"
            ),
            f"Input tokens: {agent.get('input_tokens') if agent.get('input_tokens') is not None else '—'}",
            f"Output tokens: {agent.get('output_tokens') if agent.get('output_tokens') is not None else '—'}",
            f"Total tokens: {agent.get('total_tokens') if agent.get('total_tokens') is not None else '—'}",
            f"Result file: {agent.get('result_file') or '—'}",
        ])

        if agent.get("error"):
            lines.append(f"Error: {agent['error']}")

    return "\n".join(lines) + "\n"


def export_analysis_txt(report_path, output_path=None):
    report = load_analysis_report(report_path)
    output = _output_path(report_path, "txt", output_path)

    output.write_text(
        build_analysis_text_report(report),
        encoding="utf-8",
    )

    return output


def export_analysis_csv(report_path, output_path=None):
    report = load_analysis_report(report_path)
    output = _output_path(report_path, "csv", output_path)

    fieldnames = [
        "run_id",
        "run_status",
        "total_agents",
        "completed",
        "failed",
        "success_rate",
        "total_duration_seconds",
        "summary_input_tokens",
        "summary_output_tokens",
        "summary_total_tokens",
        "agent_id",
        "provider",
        "model",
        "status",
        "duration_seconds",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "error",
        "result_file",
    ]

    agents = report.get("agents", [])

    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()

        for agent in agents or [{}]:
            writer.writerow({
                "run_id": report.get("run_id"),
                "run_status": report.get("status"),
                "total_agents": report.get("total_agents", len(agents)),
                "completed": report.get("completed", 0),
                "failed": report.get("failed", 0),
                "success_rate": report.get("success_rate"),
                "total_duration_seconds": report.get(
                    "total_duration_seconds"
                ),
                "summary_input_tokens": report.get("input_tokens"),
                "summary_output_tokens": report.get("output_tokens"),
                "summary_total_tokens": report.get("total_tokens"),
                "agent_id": agent.get("agent_id"),
                "provider": agent.get("provider"),
                "model": agent.get("model"),
                "status": agent.get("status"),
                "duration_seconds": agent.get("duration_seconds"),
                "input_tokens": agent.get("input_tokens"),
                "output_tokens": agent.get("output_tokens"),
                "total_tokens": agent.get("total_tokens"),
                "error": agent.get("error"),
                "result_file": agent.get("result_file"),
            })

    return output


def export_analysis_html(report_path, output_path=None):
    report = load_analysis_report(report_path)
    output = _output_path(report_path, "html", output_path)

    agents = report.get("agents", [])

    display_report = {
        "schema_version": report.get("schema_version", 1),
        "report_type": "orchestration",
        "orchestration_id": report.get("run_id", ""),
        "mode": "analysis",
        "generated_at": report.get("generated_at"),
        "summary": {
            "total_agents": report.get(
                "total_agents", len(agents)
            ),
            "completed": report.get("completed", 0),
            "failed": report.get("failed", 0),
            "other": max(
                0,
                report.get("total_agents", len(agents))
                - report.get("completed", 0)
                - report.get("failed", 0),
            ),
            "success_rate": report.get("success_rate", 0),
            "total_duration_seconds": report.get(
                "total_duration_seconds"
            ),
            "input_tokens": report.get("input_tokens"),
            "output_tokens": report.get("output_tokens"),
            "total_tokens": report.get("total_tokens"),
        },
        "agents": [
            {
                "agent_id": agent.get("agent_id"),
                "provider": agent.get("provider"),
                "model": agent.get("model"),
                "task_id": agent.get("result_file"),
                "status": agent.get("status"),
                "duration_seconds": agent.get("duration_seconds"),
                "tokens": {
                    "input": agent.get("input_tokens"),
                    "output": agent.get("output_tokens"),
                    "total": agent.get("total_tokens"),
                },
                "error": agent.get("error"),
                "benchmark_result": (
                    {"result_file": agent.get("result_file")}
                    if agent.get("result_file")
                    else None
                ),
            }
            for agent in agents
        ],
        "original_analysis_report": report,
    }

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_report = Path(temp_dir) / "report.json"

        with temp_report.open("w", encoding="utf-8") as file:
            json.dump(
                display_report,
                file,
                ensure_ascii=False,
            )

        export_orchestration_html(
            temp_report,
            output_path=output,
        )

    html_content = output.read_text(encoding="utf-8")

    replacements = {
        "Tameshi Orchestration Report": "Tameshi Analysis Report",
        "Orchestration ledger": "Analysis ledger",
        "orchestration</em> report": "analysis</em> report",
        "Orchestration": "Analysis",
        "Task": "Result file",
        "Benchmark": "Result file",
        "orchestration-report.json": "analysis-report.json",
        "JSON.stringify(data, null, 2)": (
            "JSON.stringify(data.original_analysis_report, null, 2)"
        ),
        '"summary", "agents"].includes(k)': (
            '"summary", "agents", "original_analysis_report"].includes(k)'
        ),
    }

    for old, new in replacements.items():
        html_content = html_content.replace(old, new)

    output.write_text(html_content, encoding="utf-8")

    return output
