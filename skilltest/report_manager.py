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
        tasks = experiment.get("tasks")
        if not isinstance(tasks, list):
            tasks = []

        task_id = experiment.get("task_id") or experiment.get("task")

        experiment_type = experiment.get("experiment_type")
        if experiment_type not in {"single", "suite"}:
            experiment_type = "suite" if tasks else "single"

        task_count = len(tasks) if experiment_type == "suite" else 1

        task_label = (
            f"Suite ({task_count} tasks)"
            if experiment_type == "suite"
            else task_id
        )

        reports.append({
            "type": "benchmark_experiment",
            "id": experiment.get("id"),
            "timestamp": experiment.get("started_at"),
            "provider": experiment.get("provider"),
            "model": experiment.get("model"),
            "task": task_label,
            "experiment_type": experiment_type,
            "task_count": task_count,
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

            summary = report.get("summary")
            if not isinstance(summary, dict):
                summary = {}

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
                        if summary
                        and summary.get("failed", 0) == 0
                        and summary.get("other", 0) == 0
                        else "failed"
                    ),
                "path": str(report_path),
            })

    def sort_key(report):
        value = report.get("timestamp")

        if isinstance(value, str):
            parsed = _timestamp(value)
            return parsed or datetime.min.replace(tzinfo=timezone.utc)

        if isinstance(value, (int, float)) and not isinstance(value, bool):
            try:
                return datetime.fromtimestamp(value, tz=timezone.utc)
            except (OverflowError, OSError, ValueError):
                pass

        return datetime.min.replace(tzinfo=timezone.utc)

    reports.sort(key=sort_key, reverse=True)

    return reports

def resolve_report(reports, identifier, report_type=None):
    """Resolve a report by latest, exact ID, position, or unique prefix."""
    candidates = list(reports)

    if report_type:
        candidates = [
            report for report in candidates
            if report.get("type") == report_type
        ]

    identifier = str(identifier).strip()

    if not identifier:
        raise ValueError("Report identifier cannot be empty.")

    if identifier.lower() == "latest":
        if not candidates:
            raise ValueError("No report found.")
        return candidates[0]

    exact_matches = [
        report for report in candidates
        if str(report.get("id", "")) == identifier
    ]

    if exact_matches:
        return exact_matches[0]

    if identifier.isdigit():
        position = int(identifier)

        if position < 1 or position > len(candidates):
            raise ValueError(
                f"No report at position {position}."
            )

        return candidates[position - 1]

    prefix_matches = [
        report for report in candidates
        if str(report.get("id", "")).startswith(identifier)
    ]

    if not prefix_matches:
        raise ValueError(f"No report found with ID: {identifier}")

    if len(prefix_matches) > 1:
        raise ValueError(
            f"Report ID prefix '{identifier}' is ambiguous."
        )

    return prefix_matches[0]

def select_reports(reports, identifiers, report_type=None):
    """Resolve multiple report identifiers, removing duplicates."""
    selected = []
    seen = set()

    for identifier in identifiers:
        report = resolve_report(
            reports,
            identifier,
            report_type=report_type,
        )

        report_id = str(report.get("id", ""))

        if report_id not in seen:
            selected.append(report)
            seen.add(report_id)

    return selected

def filter_reports(
    reports,
    report_type=None,
    status=None,
    provider=None,
    model=None,
    task=None,
):
    """Filter discovered reports by their available metadata."""
    filters = {
        "type": report_type,
        "status": status,
        "provider": provider,
        "model": model,
        "task": task,
    }

    return [
        report
        for report in reports
        if all(
            expected is None
            or str(report.get(field, "")).casefold()
            == str(expected).casefold()
            for field, expected in filters.items()
        )
    ]