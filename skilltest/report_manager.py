import json
from datetime import datetime, timezone
from pathlib import Path

from skilltest.archive_report import discover_archive


def _read_json(path):
    try:
        with path.open(encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError):
        return None


def _timestamp(value):
    if not value:
        return datetime.min.replace(tzinfo=timezone.utc)

    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    except (TypeError, ValueError):
        return datetime.min.replace(tzinfo=timezone.utc)


def discover_reports(runs_dir):
    runs_dir = Path(runs_dir)
    reports = []

    # Benchmark runs and experiments: reuse existing archive discovery.
    archive = discover_archive(runs_dir)

    for run_id, run in archive["runs"].items():
        reports.append({
            "type": "benchmark_run",
            "id": run_id,
            "timestamp": run.get("started_at"),
            "provider": run.get("provider"),
            "model": run.get("model"),
            "task": run.get("task_id"),
            "status": (
                "completed" if run.get("end_to_end_success")
                else "failed"
            ),
            "path": run.get("_result_file"),
        })

    for experiment in archive["experiments"]:
        reports.append({
            "type": "benchmark_experiment",
            "id": experiment.get("id"),
            "timestamp": experiment.get("started_at"),
            "provider": experiment.get("provider"),
            "model": experiment.get("model"),
            "task": experiment.get("task"),
            "status": experiment.get("status"),
            "path": str(
                runs_dir / "experiments"
                / str(experiment.get("id")) / "experiment.json"
            ),
        })

   
    # Analysis reports.
    analysis_dir = runs_dir / "analysis"
    if analysis_dir.is_dir():
        for summary_path in analysis_dir.glob("*/summary.json"):
            summary = _read_json(summary_path)
            if not summary:
                continue

            total = summary.get("total_agents", 0)
            completed = summary.get("completed", 0)
            failed = summary.get("failed", 0)

            status = summary.get("status")
            if status not in {"completed", "partial", "failed"}:
                if total > 0 and completed == total and failed == 0:
                    status = "completed"
                elif completed > 0 and failed > 0:
                    status = "partial"
                else:
                    status = "failed"

            reports.append({
                "type": "analysis",
                "id": summary.get("run_id", summary_path.parent.name),
                "timestamp": (
                    summary.get("generated_at")
                    or summary.get("started_at")
                    or summary_path.stat().st_mtime
                ),
                "provider": None,
                "model": None,
                "task": None,
                "status": status,
                "path": str(summary_path),
            })


    # Orchestration reports. Ignore report.export.* files.
    orchestration_dir = runs_dir / "orchestration"
    if orchestration_dir.is_dir():
        for report_path in orchestration_dir.glob("*/report.json"):
            report = _read_json(report_path)
            if not report:
                continue

            summary = report.get("summary", {})

            reports.append({
                "type": "orchestration",
                "id": report.get(
                    "orchestration_id", report_path.parent.name
                ),
                "timestamp": report.get("generated_at"),
                "provider": None,
                "model": None,
                "task": None,
                "status": (
                    "completed"
                    if summary.get("failed", 0) == 0
                    and summary.get("other", 0) == 0
                    else "failed"
                ),
                "path": str(report_path),
            })

    reports.sort(
        key=lambda report: (
            _timestamp(report["timestamp"])
            if isinstance(report["timestamp"], str)
            else datetime.fromtimestamp(
                report["timestamp"], tz=timezone.utc
            ) if isinstance(report["timestamp"], (int, float))
            else datetime.min.replace(tzinfo=timezone.utc)
        ),
        reverse=True,
    )

    return reports