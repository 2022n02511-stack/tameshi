import csv
import html
import json
from pathlib import Path
from skilltest.html_theme import build_page
from skilltest.orchestration.orchestration_export_html import _ORCHESTRATION_SCRIPT

def load_orchestration_report(report_path):
    report_path = Path(report_path).expanduser()

    with report_path.open("r", encoding="utf-8") as file:
        report = json.load(file)

    if report.get("report_type") != "orchestration":
        raise ValueError(
            f"Not an orchestration report: {report_path}"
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


def export_orchestration_json(
    report_path,
    output_path=None,
):
    report = load_orchestration_report(report_path)
    output = _output_path(report_path, "json", output_path)

    with output.open("w", encoding="utf-8") as file:
        json.dump(
            report,
            file,
            indent=2,
            ensure_ascii=False,
        )
        file.write("\n")

    return output


def build_orchestration_text_report(report):
    summary = report.get("summary", {})
    agents = report.get("agents", [])

    lines = [
        "TAMESHI ORCHESTRATION REPORT",
        "=" * 32,
        f"Orchestration ID: {report.get('orchestration_id', '')}",
        f"Mode: {report.get('mode', '')}",
        "",
        "SUMMARY",
        "-" * 32,
        f"Total agents: {summary.get('total_agents', len(agents))}",
        f"Completed: {summary.get('completed', 0)}",
        f"Failed: {summary.get('failed', 0)}",
        f"Other: {summary.get('other', 0)}",
        f"Execution success rate: {summary.get('success_rate', 0):.1f}%",
        (
            "Total duration: "
            f"{summary.get('total_duration_seconds', 0):.2f}s"
        ),
        f"Input tokens: {summary.get('input_tokens', 0)}",
        f"Output tokens: {summary.get('output_tokens', 0)}",
        f"Total tokens: {summary.get('total_tokens', 0)}",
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
            f"Task: {agent.get('task_id', '')}",
            f"Status: {agent.get('status', '')}",
            f"Failure category: {agent.get('failure_category') or '—'}",
            (
                "Duration: "
                f"{agent['duration_seconds']:.2f}s"
                if agent.get("duration_seconds") is not None
                else "Duration: unavailable"
            ),
        ])

        tokens = agent.get("tokens") or {}
        lines.append(f"Input tokens: {tokens.get('input', '—')}")
        lines.append(f"Output tokens: {tokens.get('output', '—')}")
        lines.append(f"Total tokens: {tokens.get('total', '—')}")

        if agent.get("error"):
            lines.append(f"Error: {agent['error']}")

        benchmark_result = agent.get("benchmark_result")
        if benchmark_result is not None:
            lines.append(
                "Benchmark result: "
                + json.dumps(benchmark_result, ensure_ascii=False)
            )

    return "\n".join(lines) + "\n"


def export_orchestration_txt(
    report_path,
    output_path=None,
):
    report = load_orchestration_report(report_path)
    output = _output_path(report_path, "txt", output_path)

    output.write_text(
        build_orchestration_text_report(report),
        encoding="utf-8",
    )

    return output


def export_orchestration_csv(
    report_path,
    output_path=None,
):
    report = load_orchestration_report(report_path)
    output = _output_path(report_path, "csv", output_path)

    summary = report.get("summary", {})
    agents = report.get("agents", [])

    fieldnames = [
        "orchestration_id",
        "mode",
        "total_agents",
        "completed",
        "failed",
        "other",
        "success_rate",
        "total_duration_seconds",
        "summary_input_tokens",
        "summary_output_tokens",
        "summary_total_tokens",
        "agent_id",
        "provider",
        "model",
        "task_id",
        "status",
        "failure_category",
        "error",
        "duration_seconds",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "benchmark_result",
    ]

    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()

        rows = agents or [{}]

        for agent in rows:
            tokens = agent.get("tokens") or {}

            writer.writerow({
                "orchestration_id": report.get("orchestration_id"),
                "mode": report.get("mode"),
                "total_agents": summary.get("total_agents", len(agents)),
                "completed": summary.get("completed", 0),
                "failed": summary.get("failed", 0),
                "other": summary.get("other", 0),
                "success_rate": summary.get("success_rate", 0),
                "total_duration_seconds": summary.get(
                    "total_duration_seconds", 0
                ),
                "summary_input_tokens": summary.get("input_tokens", 0),
                "summary_output_tokens": summary.get("output_tokens", 0),
                "summary_total_tokens": summary.get("total_tokens", 0),
                "agent_id": agent.get("agent_id"),
                "provider": agent.get("provider"),
                "model": agent.get("model"),
                "task_id": agent.get("task_id"),
                "status": agent.get("status"),
                "failure_category": agent.get("failure_category"),
                "error": agent.get("error"),
                "duration_seconds": agent.get("duration_seconds"),
                "input_tokens": tokens.get("input"),
                "output_tokens": tokens.get("output"),
                "total_tokens": tokens.get("total"),
                "benchmark_result": (
                    json.dumps(
                        agent["benchmark_result"],
                        ensure_ascii=False,
                    )
                    if agent.get("benchmark_result") is not None
                    else None
                ),
            })

    return output

def export_orchestration_html(
    report_path,
    output_path=None,
):
    report = load_orchestration_report(report_path)
    output = _output_path(report_path, "html", output_path)

    orchestration_id = report.get("orchestration_id") or ""
    page = build_page(
        title="Tameshi Orchestration Report",
        command=f"tameshi orchestration show {orchestration_id}".strip(),
        download="orchestration-report.json",
        data=report,
        script=_ORCHESTRATION_SCRIPT,
    )

    output.write_text(page, encoding="utf-8")
    return output

