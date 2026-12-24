import json
from datetime import datetime, timezone
from pathlib import Path
import csv
from skilltest.archive_report import (
    calculate_summary,
    discover_archive,
)
from skilltest.individual_report_html import _INDIVIDUAL_SCRIPT
from skilltest.archive_html_report import _ARCHIVE_SCRIPT
from skilltest.html_theme import build_page
from skilltest.statistical_comparison import build_statistical_comparison

def read_text_artifact(path):
    """Read a text artifact without failing the complete export."""
    path = Path(path)

    if not path.is_file():
        return {
            "status": "missing",
            "content": None,
        }

    try:
        return {
            "status": "available",
            "content": path.read_text(encoding="utf-8"),
        }
    except (OSError, UnicodeDecodeError):
        return {
            "status": "unreadable",
            "content": None,
        }


def safe_relative_path(path, root):
    """Return a path relative to root, rejecting external paths."""
    try:
        resolved = Path(path).resolve()
        resolved_root = Path(root).resolve()

        if resolved.is_relative_to(resolved_root):
            return resolved.relative_to(resolved_root).as_posix()
    except (OSError, RuntimeError, TypeError, ValueError):
        pass

    return None

def safe_artifact_path(path, root):
    """Resolve an artifact path only when it remains inside root."""
    if not path:
        return None

    try:
        candidate = Path(path).resolve(strict=True)
        resolved_root = Path(root).resolve(strict=True)

        if not candidate.is_relative_to(resolved_root):
            return None

        if not candidate.is_file():
            return None

        return candidate
    except (OSError, RuntimeError, TypeError, ValueError):
        return None

def workspace_inventory(workspace_path, root):
    """List workspace files without including their contents."""
    if not workspace_path:
        return {
            "status": "missing",
            "path": None,
            "files": [],
        }

    try:
        workspace = Path(workspace_path).resolve()
        resolved_root = Path(root).resolve()

        if not workspace.is_relative_to(resolved_root):
            return {
                "status": "outside_archive",
                "path": None,
                "files": [],
            }

        if not workspace.is_dir():
            return {
                "status": "missing",
                "path": safe_relative_path(workspace, root),
                "files": [],
            }

        files = []

        for path in sorted(workspace.rglob("*")):
            if not path.is_file():
                continue

            relative = safe_relative_path(path, workspace)

            if relative is not None:
                files.append(relative)

        return {
            "status": "available",
            "path": safe_relative_path(workspace, root),
            "files": files,
        }

    except (OSError, RuntimeError, TypeError, ValueError):
        return {
            "status": "unreadable",
            "path": None,
            "files": [],
        }


def build_run_export(record, runs_root):
    """Build a JSON-safe representation of one discovered run."""
    result_file = record.get("_result_file")

    result_relative = (
        safe_relative_path(result_file, runs_root)
        if result_file
        else None
    )

    # Never read artifacts beside a result file outside the archive.
    run_dir = Path(result_file).resolve().parent if result_relative else None
    prompt_path = (
        safe_artifact_path(run_dir / "prompt.txt", runs_root)
        if run_dir
        else None
    )

    workspace_path = record.get("workspace")

    if not workspace_path and run_dir:
        workspace_path = run_dir / "workspace"

    agent = record.get("agent_result")
    if not isinstance(agent, dict):
        agent = {}

    exported_record = dict(record)

    exported_record["_result_file"] = result_relative

    if workspace_path:
        exported_record["workspace"] = (
            safe_relative_path(workspace_path, runs_root)
        )

    return {
        "record": exported_record,
        "artifacts": {
            "result": {
                "status": "available" if result_relative else "unknown",
                "path": result_relative,
            },
            "prompt": read_text_artifact(prompt_path)
            if prompt_path
            else {
                "status": "missing",
                "content": None,
            },
            "agent_response": {
                "status": (
                    "available"
                    if isinstance(agent.get("response"), str)
                    and agent["response"]
                    else "missing"
                ),
                "content": agent.get("response")
                if isinstance(agent.get("response"), str)
                else None,
            },
            "workspace": workspace_inventory(
                workspace_path,
                runs_root,
            ),
        },
    }


def load_experiment_artifacts(runs_root, experiment_id):
    """Load experiment metadata when the source files are available."""
    experiments_root = (Path(runs_root) / "experiments").resolve()
    experiment_dir = (
        experiments_root / str(experiment_id)
    ).resolve()

    if not experiment_dir.is_relative_to(experiments_root):
        return {
            "experiment": {
                "status": "unreadable",
                "data": None,
            },
            "manifest": {
                "status": "unreadable",
                "data": None,
            },
        }

    result = {}

    for key, filename in (
        ("experiment", "experiment.json"),
        ("manifest", "experiment_manifest.json"),
    ):
        path = safe_artifact_path(
            experiment_dir / filename,
            experiments_root,
        )

        if path is None:
          result[key] = {
              "status": (
                  "unreadable"
                  if (experiment_dir / filename).is_symlink()
                  else "missing"
              ),
              "data": None,
          }
          continue

        try:
            with path.open(encoding="utf-8") as file:
                result[key] = {
                    "status": "available",
                    "data": json.load(file),
                }
        except FileNotFoundError:
            result[key] = {
                "status": "missing",
                "data": None,
            }
        except (OSError, ValueError, TypeError):
            result[key] = {
                "status": "unreadable",
                "data": None,
            }

    return result

def build_run_report_export(runs_dir, run_id):
    """Build a complete export payload for one benchmark run."""
    archive = discover_archive(runs_dir)
    record = archive.get("runs", {}).get(str(run_id))

    if record is None:
        raise ValueError(f"Benchmark run not found: {run_id}")

    return {
        "schema_version": 1,
        "report_type": "benchmark_run",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "run": build_run_export(record, runs_dir),
    }

def build_experiment_statistical_comparison(artifacts):
    """Build statistical comparison from an experiment's canonical artifact."""
    if not isinstance(artifacts, dict):
        artifacts = {}

    experiment_artifact = artifacts.get("experiment")
    if not isinstance(experiment_artifact, dict):
        experiment_artifact = {}

    experiment_data = experiment_artifact.get("data")

    if (
        experiment_artifact.get("status") == "available"
        and isinstance(experiment_data, dict)
    ):
        return build_statistical_comparison(experiment_data)

    return {
        "schema_version": 1,
        "status": "unavailable",
        "method": "hierarchical_paired_bootstrap",
        "confidence_level": 0.95,
        "bootstrap_resamples": 10_000,
        "sampling_unit": "task",
        "task_weighting": "equal",
        "equivalence_margin_pp": None,
        "unavailable_reason": (
            "Original experiment artifact is missing or unreadable."
        ),
        "comparisons": {},
    }




def build_experiment_report_export(runs_dir, experiment_id):
    """Build a complete export payload for one benchmark experiment."""
    archive = discover_archive(runs_dir)

    experiment = next(
        (
            item for item in archive.get("experiments", [])
            if str(item.get("id")) == str(experiment_id)
        ),
        None,
    )

    if experiment is None:
        raise ValueError(
            f"Benchmark experiment not found: {experiment_id}"
        )

    artifacts = load_experiment_artifacts(runs_dir, experiment_id)
    experiment_artifact = artifacts.get("experiment", {})
    experiment_data = experiment_artifact.get("data")

    if (
        experiment_artifact.get("status") == "available"
        and isinstance(experiment_data, dict)
    ):
        statistical_comparison = build_statistical_comparison(
            experiment_data
        )
    else:
        statistical_comparison = {
            "schema_version": 1,
            "status": "unavailable",
            "method": "hierarchical_paired_bootstrap",
            "confidence_level": 0.95,
            "bootstrap_resamples": 10_000,
            "sampling_unit": "task",
            "task_weighting": "equal",
            "equivalence_margin_pp": None,
            "unavailable_reason": (
                "Original experiment artifact is missing or unreadable."
            ),
            "comparisons": {},
        }

    runs = [
        build_run_export(record, runs_dir)
        for record in archive.get("runs", {}).values()
        if str(record.get("_experiment_id")) == str(experiment_id)
    ]

    return {
        "schema_version": 1,
        "report_type": "benchmark_experiment",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": experiment,
        "artifacts": artifacts,
        "statistical_comparison": statistical_comparison,
        "runs": runs,
    }


def export_individual_json_report(
    runs_dir,
    report_id,
    report_type,
    output_path=None,
):
    """Export one benchmark run or experiment as JSON."""
    root = Path(runs_dir)

    if report_type == "benchmark_run":
        data = build_run_report_export(root, report_id)
        default_name = f"{report_id}.json"
        report_folder = "runs"
    elif report_type == "benchmark_experiment":
        data = build_experiment_report_export(root, report_id)
        default_name = f"{report_id}.json"
        report_folder = "experiments"
    else:
        raise ValueError(f"Unsupported individual report type: {report_type}")

    if output_path is None:
        output_path = (
            root / "reports" / report_folder / default_name
        )

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    return output_path


def export_individual_csv_report(
    runs_dir,
    report_id,
    report_type,
    output_path=None,
):
    """Export one benchmark run or experiment as CSV."""
    root = Path(runs_dir)

    if report_type == "benchmark_run":
        data = build_run_report_export(root, report_id)
        runs = [data["run"]]
        report_folder = "runs"
    elif report_type == "benchmark_experiment":
        data = build_experiment_report_export(root, report_id)
        runs = data.get("runs", [])
        report_folder = "experiments"
    else:
        raise ValueError(
            f"Unsupported individual report type: {report_type}"
        )

    if output_path is None:
        output_path = (
            root / "reports" / report_folder / f"{report_id}.csv"
        )

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "record_type",
        # Run fields
        "run_id",
        "task_id",
        "provider",
        "model",
        "condition",
        "agent_success",
        "evaluation_passed",
        "end_to_end_success",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "duration_seconds",
        "failure_category",
        # Statistical comparison fields
        "comparison_name",
        "priority",
        "comparator",
        "comparison_status",
        "method",
        "confidence_level",
        "effect_pp",
        "ci_lower_pp",
        "ci_upper_pp",
        "verdict",
        "inference_status",
        "contributing_tasks",
        "matched_pairs",
        "scheduled_pairs",
        "excluded_pairs",
        "pair_coverage",
        "condition_coverage",
        "exclusions_by_reason",
        "unavailable_reason",
    ]

    with output_path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=fieldnames,
        )
        writer.writeheader()

        # Preserve the existing individual run records.
        for item in runs:
            if not isinstance(item, dict):
                continue

            record = item.get("record")
            if not isinstance(record, dict):
                record = {}

            agent_result = record.get("agent_result")
            if not isinstance(agent_result, dict):
                agent_result = {}

            writer.writerow({
                "record_type": "run",
                "run_id": record.get("run_id"),
                "task_id": record.get("task_id"),
                "provider": record.get("provider"),
                "model": record.get("model"),
                "condition": record.get("condition"),
                "agent_success": record.get("agent_success"),
                "evaluation_passed": record.get("evaluation_passed"),
                "end_to_end_success": record.get("end_to_end_success"),
                "input_tokens": record.get("_input_tokens"),
                "output_tokens": record.get("_output_tokens"),
                "total_tokens": record.get("_total_tokens"),
                "duration_seconds": agent_result.get("duration_seconds"),
                "failure_category": (
                    record.get("failure_category")
                    or agent_result.get("failure_category")
                ),
            })

        # Statistical comparison rows are specific to experiments.
        if report_type == "benchmark_experiment":
            comparison_data = data.get("statistical_comparison")

            if not isinstance(comparison_data, dict):
                comparison_data = {
                    "status": "unavailable",
                    "unavailable_reason": (
                        "Statistical comparison data is missing."
                    ),
                }

            comparisons = comparison_data.get("comparisons")
            if not isinstance(comparisons, dict):
                comparisons = {}

            if comparison_data.get("status") != "available":
                writer.writerow({
                    "record_type": "statistical_comparison",
                    "comparison_status": comparison_data.get(
                        "status", "unavailable"
                    ),
                    "method": comparison_data.get("method"),
                    "confidence_level": comparison_data.get(
                        "confidence_level"
                    ),
                    "unavailable_reason": comparison_data.get(
                        "unavailable_reason"
                    ),
                })
            else:
                for name, comparison in comparisons.items():
                    if not isinstance(comparison, dict):
                        continue

                    writer.writerow({
                        "record_type": "statistical_comparison",
                        "comparison_name": name,
                        "priority": comparison.get("priority"),
                        "comparator": comparison.get("comparator"),
                        "comparison_status": comparison_data.get("status"),
                        "method": comparison_data.get("method"),
                        "confidence_level": comparison_data.get(
                            "confidence_level"
                        ),
                        "effect_pp": comparison.get("effect_pp"),
                        "ci_lower_pp": comparison.get("ci_lower_pp"),
                        "ci_upper_pp": comparison.get("ci_upper_pp"),
                        "verdict": comparison.get("verdict"),
                        "inference_status": comparison.get(
                            "inference_status"
                        ),
                        "contributing_tasks": comparison.get(
                            "contributing_tasks"
                        ),
                        "matched_pairs": comparison.get("matched_pairs"),
                        "scheduled_pairs": comparison.get("scheduled_pairs"),
                        "excluded_pairs": comparison.get("excluded_pairs"),
                        "pair_coverage": comparison.get("pair_coverage"),
                        "condition_coverage": json.dumps(
                            comparison.get("condition_coverage", {}),
                            ensure_ascii=False,
                        ),
                        "exclusions_by_reason": json.dumps(
                            comparison.get("exclusions_by_reason", {}),
                            ensure_ascii=False,
                        ),
                    })

    return output_path

def _task_summary_lines(tasks, indent="  "):
    """Format per-task, per-condition observation metrics."""
    if not isinstance(tasks, list) or not tasks:
        return []

    valid_tasks = [
        task
        for task in tasks
        if isinstance(task, dict)
        and isinstance(task.get("summary"), dict)
    ]

    if not valid_tasks:
        return []

    lines = [
        f"{indent}Task | Condition | Scheduled | Valid | Invalid | Coverage | Pass rate"
    ]

    for task in valid_tasks:
        if not isinstance(task, dict):
            continue

        task_id = task.get("task_id", "Unknown")
        summary = task.get("summary")

        if not isinstance(summary, dict):
            continue

        for condition in ("baseline", "skill", "control"):
            item = summary.get(condition)

            if not isinstance(item, dict):
                item = {}

            coverage = item.get("observation_coverage")
            pass_rate = item.get("valid_observation_pass_rate")

            coverage_text = (
                f"{coverage:.1%}"
                if isinstance(coverage, (int, float))
                else "N/A"
            )
            pass_rate_text = (
                f"{pass_rate:.1%}"
                if isinstance(pass_rate, (int, float))
                else "N/A"
            )

            lines.append(
                f"{indent}{task_id} | {condition} | "
                f"{item.get('scheduled_runs', 0)} | "
                f"{item.get('valid_observations', 0)} | "
                f"{item.get('invalid_observations', 0)} | "
                f"{coverage_text} | {pass_rate_text}"
            )

    return lines

def _statistical_comparison_lines(comparison_data):
    """Format statistical comparison results for plain-text exports."""
    if not isinstance(comparison_data, dict):
        comparison_data = {}

    lines = [
        "STATISTICAL COMPARISON",
        "-" * 60,
        f"Status: {comparison_data.get('status', 'unavailable')}",
        f"Method: {comparison_data.get('method', '-')}",
        f"Confidence level: {comparison_data.get('confidence_level', '-')}",
    ]

    if comparison_data.get("status") != "available":
        lines.append(
            "Reason: "
            + str(
                comparison_data.get(
                    "unavailable_reason",
                    "Statistical comparison data is unavailable.",
                )
            )
        )
        return lines

    comparisons = comparison_data.get("comparisons")
    if not isinstance(comparisons, dict) or not comparisons:
        lines.append("No comparison results are available.")
        return lines

    for name, result in comparisons.items():
        if not isinstance(result, dict):
            continue

        lines.extend([
            "",
            name.replace("_", " ").title(),
            f"  Priority: {result.get('priority', '-')}",
            f"  Comparator: {result.get('comparator', '-')}",
            f"  Effect: {result.get('effect_pp', 'N/A')} pp",
            (
                "  95% CI: "
                f"[{result.get('ci_lower_pp', 'N/A')}, "
                f"{result.get('ci_upper_pp', 'N/A')}]"
            ),
            f"  Verdict: {result.get('verdict', 'Unavailable')}",
            f"  Inference status: {result.get('inference_status', '-')}",
            f"  Contributing tasks: {result.get('contributing_tasks', '-')}",
            f"  Matched pairs: {result.get('matched_pairs', '-')}",
            f"  Scheduled pairs: {result.get('scheduled_pairs', '-')}",
            f"  Excluded pairs: {result.get('excluded_pairs', '-')}",
            f"  Pair coverage: {result.get('pair_coverage', '-')}",
        ])

        exclusions = result.get("exclusions_by_reason")
        if isinstance(exclusions, dict) and exclusions:
            lines.append("  Exclusions by reason:")
            for reason, count in exclusions.items():
                lines.append(f"    {reason}: {count}")

        per_task = result.get("per_task")
        if isinstance(per_task, list) and per_task:
            lines.append("  Per-task results:")
            for task in per_task:
                if not isinstance(task, dict):
                    continue
                lines.append(
                    "    "
                    f"{task.get('task_id', '-')}: "
                    f"{task.get('effect_pp', 'N/A')} pp"
                )

    lines.extend([
        "",
        "Note: Tasks are equally weighted. "
        "Confidence intervals use hierarchical paired bootstrap.",
    ])

    return lines

def build_individual_text_report(data):
    """Render one benchmark run or experiment as plain text."""
    lines = [
        "TAMESHI BENCHMARK REPORT",
        "=" * 60,
        f"Report type: {data.get('report_type', '-')}",
        f"Generated at: {data.get('generated_at', '-')}",
        "",
    ]

    if data.get("report_type") == "benchmark_run":
        runs = [data.get("run", {})]
    else:
        summary = data.get("summary")
        if not isinstance(summary, dict):
            summary = {}
        lines.extend([
            "EXPERIMENT SUMMARY",
            "-" * 60,
        ])

        for key, value in summary.items():
            if not key.startswith("_") and key != "tasks":
                lines.append(f"{key}: {value}")

        task_lines = _task_summary_lines(summary.get("tasks"))

        if task_lines:
            lines.extend([
                "",
                "TASK SUMMARIES",
                "-" * 60,
                *task_lines,
            ])

        lines.extend([
            "",
            *_statistical_comparison_lines(
                data.get("statistical_comparison")
            ),
            "",
        ])

        runs = data.get("runs", [])

    for index, item in enumerate(runs, start=1):
        record = item.get("record") or {}
        artifacts = item.get("artifacts")
        if not isinstance(artifacts, dict):
            artifacts = {}
        agent_result = record.get("agent_result")
        if not isinstance(agent_result, dict):
            agent_result = {}

        lines.extend([
            f"RUN {index}",
            "-" * 60,
        ])

        fields = [
            ("Run ID", record.get("run_id")),
            ("Task ID", record.get("task_id")),
            ("Provider", record.get("provider")),
            ("Model", record.get("model")),
            ("Condition", record.get("condition")),
            ("Agent success", record.get("agent_success")),
            ("Evaluation passed", record.get("evaluation_passed")),
            ("End-to-end success", record.get("end_to_end_success")),
            ("Input tokens", record.get("_input_tokens")),
            ("Output tokens", record.get("_output_tokens")),
            ("Total tokens", record.get("_total_tokens")),
            ("Duration (seconds)", agent_result.get("duration_seconds")),
            (
                "Failure category",
                record.get("failure_category")
                or agent_result.get("failure_category"),
            ),
        ]

        for label, value in fields:
            lines.append(f"{label}: {value if value is not None else '-'}")

        lines.extend(["", "ARTIFACTS"])

        for name, artifact in artifacts.items():
            if isinstance(artifact, dict):
                lines.append(
                    f"{name}: {artifact.get('status', 'unknown')}"
                )

        response = artifacts.get("agent_response")
        if not isinstance(response, dict):
            response = {}
        if response.get("content"):
            lines.extend([
                "",
                "AGENT RESPONSE",
                "-" * 60,
                response["content"],
            ])

        lines.append("")

    return "\n".join(lines)


def export_individual_txt_report(
    runs_dir,
    report_id,
    report_type,
    output_path=None,
):
    """Export one benchmark run or experiment as plain text."""
    root = Path(runs_dir)

    if report_type == "benchmark_run":
        data = build_run_report_export(root, report_id)
        report_folder = "runs"
    elif report_type == "benchmark_experiment":
        data = build_experiment_report_export(root, report_id)
        report_folder = "experiments"
    else:
        raise ValueError(
            f"Unsupported individual report type: {report_type}"
        )

    if output_path is None:
        output_path = (
            root / "reports" / report_folder / f"{report_id}.txt"
        )

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        build_individual_text_report(data),
        encoding="utf-8",
    )

    return output_path


def _individual_html_report_document(data):
    """Build a self-contained HTML page for one benchmark report."""
    is_run = data.get("report_type") == "benchmark_run"

    if is_run:
        record = (data.get("run") or {}).get("record") or {}
        report_id = record.get("run_id") or ""
        kind, download = "run", "benchmark-run-report.json"
        title = "Tameshi Benchmark Run"
    else:
        report_id = data.get("experiment_id") or ""
        if not report_id:
            for item in data.get("runs") or []:
                record = (item or {}).get("record") or {}
                if record.get("_experiment_id"):
                    report_id = record["_experiment_id"]
                    break
        kind, download = "experiment", "benchmark-experiment-report.json"
        title = "Tameshi Benchmark Experiment"

    command = f"tameshi reports show {report_id}".strip()

    return build_page(
        title=title,
        command=command,
        download=download,
        data=data,
        script=_INDIVIDUAL_SCRIPT,
    )


def export_individual_html_report(
    runs_dir,
    report_id,
    report_type,
    output_path=None,
):
    """Export one benchmark run or experiment as HTML."""
    root = Path(runs_dir)

    if report_type == "benchmark_run":
        data = build_run_report_export(root, report_id)
        report_folder = "runs"
    elif report_type == "benchmark_experiment":
        data = build_experiment_report_export(root, report_id)
        report_folder = "experiments"
    else:
        raise ValueError(
            f"Unsupported individual report type: {report_type}"
        )

    if output_path is None:
        output_path = (
            root / "reports" / report_folder / f"{report_id}.html"
        )

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        _individual_html_report_document(data),
        encoding="utf-8",
    )

    return output_path


def build_archive_export(runs_dir, provider=None, model=None):
    """Build the complete machine-readable archive export."""
    root = Path(runs_dir).resolve()

    archive = discover_archive(
        runs_dir=root,
        provider=provider,
        model=model,
    )

    runs = [
        build_run_export(record, root)
        for record in archive["runs"].values()
    ]

    experiments = []

    for experiment in archive["experiments"]:
        experiment_id = experiment["id"]

        artifacts = load_experiment_artifacts(
            root,
            experiment_id,
        )

        experiments.append({
            "summary": experiment,
            "artifacts": artifacts,
            "statistical_comparison": (
                build_experiment_statistical_comparison(artifacts)
            ),
        })

    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "filters": {
            "provider": provider,
            "model": model,
        },
        "summary": calculate_summary(archive["runs"]),
        "inventory": archive["inventory"],
        "issues": archive["issues"],
        "experiments": experiments,
        "runs": runs,
    }


def export_json_report(
    runs_dir,
    provider=None,
    model=None,
    output_path=None,
):
    """Write the archive export as formatted JSON."""
    root = Path(runs_dir)

    if output_path is None:
        output_path = (
            root / "reports" / "archive" / "archive-report.json"
        )

    output_path = Path(output_path)

    data = build_archive_export(
        runs_dir=root,
        provider=provider,
        model=model,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(
            data,
            file,
            indent=2,
            ensure_ascii=False,
            default=str,
        )
        file.write("\n")

    return output_path

def _html_report_document(data):
    """Build a self-contained interactive HTML archive report."""
    return build_page(
        title="Tameshi Archive Report",
        command="tameshi reports archive",
        download="archive-report.json",
        data=data,
        script=_ARCHIVE_SCRIPT,
    )


def export_html_report(
    runs_dir,
    provider=None,
    model=None,
    output_path=None,
):
    """Write a self-contained interactive HTML archive report."""
    root = Path(runs_dir)

    if output_path is None:
        output_path = (
            root / "reports" / "archive" / "archive-report.html"
        )

    output_path = Path(output_path)

    data = build_archive_export(
        runs_dir=root,
        provider=provider,
        model=model,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        _html_report_document(data),
        encoding="utf-8",
    )

    return output_path


def build_text_report(data):
    """Build a concise plain-text archive snapshot."""
    if not isinstance(data, dict):
        data = {}

    summary = data.get("summary")
    if not isinstance(summary, dict):
        summary = {}

    experiments = data.get("experiments")
    if not isinstance(experiments, list):
        experiments = []

    runs = data.get("runs")
    if not isinstance(runs, list):
        runs = []

    issues = data.get("issues")
    if not isinstance(issues, dict):
        issues = {}

    lines = [
        "SKILLTEST ARCHIVE REPORT",
        "=" * 60,
        f"Generated: {data.get('generated_at', 'Unknown')}",
        "",
        "SUMMARY",
        "-" * 60,
    ]

    for key, value in summary.items():
        lines.append(f"{key.replace('_', ' ').title()}: {value}")

    lines.extend([
        "",
        f"Experiments: {len(experiments)}",
        f"Runs: {len(runs)}",
        "",
        "EXPERIMENTS",
        "-" * 60,
    ])

    for item in experiments:
        if not isinstance(item, dict):
            item = {}

        experiment = item.get("summary")
        if not isinstance(experiment, dict):
            experiment = {}

        lines.append(
            f"{experiment.get('id', 'Unknown')} | "
            f"Task: {experiment.get('task', 'Unknown')} | "
            f"Provider: {experiment.get('provider', 'Unknown')} | "
            f"Model: {experiment.get('model', 'Unknown')} | "
            f"Runs: {experiment.get('run_count', 0)} | "
            f"Status: {experiment.get('status', 'Unknown')}"
        )

        task_lines = _task_summary_lines(experiment.get("tasks"))

        if task_lines:
            lines.extend([
                "",
                "  TASK SUMMARIES",
                *task_lines,
            ])

        lines.extend([
            "",
            *_statistical_comparison_lines(
                item.get("statistical_comparison")
            ),
        ])

    lines.extend([
        "",
        "RUNS",
        "-" * 60,
    ])

    for item in runs:
        if not isinstance(item, dict):
            item = {}

        record = item.get("record")
        if not isinstance(record, dict):
            record = {}

        artifacts = item.get("artifacts")
        if not isinstance(artifacts, dict):
            artifacts = {}

        lines.append(
            f"{record.get('run_id', 'Unknown')} | "
            f"{record.get('provider', 'Unknown')} | "
            f"{record.get('model', 'Unknown')} | "
            f"{record.get('condition', 'N/A')} | "
            f"Success: {record.get('end_to_end_success', 'Unknown')}"
        )

        statuses = []
        for name, artifact in artifacts.items():
            if not isinstance(artifact, dict):
                artifact = {}
            statuses.append(
                f"{name}: {artifact.get('status', 'unknown')}"
            )

        lines.append(f"  Artifacts: {', '.join(statuses)}")

    lines.extend([
        "",
        "ARCHIVE ISSUES",
        "-" * 60,
        json.dumps(issues, indent=2, ensure_ascii=False),
        "",
    ])

    return "\n".join(lines)


def export_txt_report(
    runs_dir,
    provider=None,
    model=None,
    output_path=None,
):
    """Write a concise plain-text archive report."""
    root = Path(runs_dir)

    if output_path is None:
        output_path = (
            root / "reports" / "archive" / "archive-report.txt"
        )

    output_path = Path(output_path)

    data = build_archive_export(
        runs_dir=root,
        provider=provider,
        model=model,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        build_text_report(data),
        encoding="utf-8",
    )

    return output_path




def export_csv_report(
    runs_dir,
    provider=None,
    model=None,
    output_path=None,
):
    """Export archive runs and experiment statistical comparisons as CSV."""
    root = Path(runs_dir)

    if output_path is None:
        output_path = (
            root / "reports" / "archive" / "archive-runs.csv"
        )

    output_path = Path(output_path)

    data = build_archive_export(
        runs_dir=root,
        provider=provider,
        model=model,
    )

    if not isinstance(data, dict):
        data = {}

    runs = data.get("runs")
    if not isinstance(runs, list):
        runs = []

    experiments = data.get("experiments")
    if not isinstance(experiments, list):
        experiments = []

    fieldnames = [
        "record_type",
        "experiment_id",
        "run_id",
        "task_id",
        "provider",
        "model",
        "condition",
        "agent_success",
        "evaluation_passed",
        "end_to_end_success",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "duration_seconds",
        "failure_category",
        "comparison_name",
        "priority",
        "comparator",
        "comparison_status",
        "method",
        "confidence_level",
        "effect_pp",
        "ci_lower_pp",
        "ci_upper_pp",
        "verdict",
        "inference_status",
        "contributing_tasks",
        "matched_pairs",
        "scheduled_pairs",
        "excluded_pairs",
        "pair_coverage",
        "condition_coverage",
        "exclusions_by_reason",
        "unavailable_reason",
    ]

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=fieldnames,
        )
        writer.writeheader()

        # Preserve the existing run-level records.
        for item in runs:
            if not isinstance(item, dict):
                item = {}

            record = item.get("record")
            if not isinstance(record, dict):
                record = {}

            agent_result = record.get("agent_result")
            if not isinstance(agent_result, dict):
                agent_result = {}

            writer.writerow({
                "record_type": "run",
                "run_id": record.get("run_id"),
                "task_id": record.get("task_id"),
                "provider": record.get("provider"),
                "model": record.get("model"),
                "condition": record.get("condition"),
                "agent_success": record.get("agent_success"),
                "evaluation_passed": record.get("evaluation_passed"),
                "end_to_end_success": record.get("end_to_end_success"),
                "input_tokens": record.get("_input_tokens"),
                "output_tokens": record.get("_output_tokens"),
                "total_tokens": record.get("_total_tokens"),
                "duration_seconds": agent_result.get("duration_seconds"),
                "failure_category": (
                    record.get("failure_category")
                    or agent_result.get("failure_category")
                ),
            })

        # Add independent statistical comparison rows per experiment.
        for item in experiments:
            if not isinstance(item, dict):
                continue

            summary = item.get("summary")
            if not isinstance(summary, dict):
                summary = {}

            experiment_id = summary.get("id") or item.get("id")

            comparison_data = item.get("statistical_comparison")
            if not isinstance(comparison_data, dict):
                comparison_data = {
                    "status": "unavailable",
                    "unavailable_reason": (
                        "Statistical comparison data is missing."
                    ),
                }

            comparisons = comparison_data.get("comparisons")
            if not isinstance(comparisons, dict):
                comparisons = {}

            common_fields = {
                "record_type": "statistical_comparison",
                "experiment_id": experiment_id,
                "comparison_status": comparison_data.get(
                    "status", "unavailable"
                ),
                "method": comparison_data.get("method"),
                "confidence_level": comparison_data.get(
                    "confidence_level"
                ),
                "unavailable_reason": comparison_data.get(
                    "unavailable_reason"
                ),
            }

            if comparison_data.get("status") != "available":
                writer.writerow(common_fields)
                continue

            for name, comparison in comparisons.items():
                if not isinstance(comparison, dict):
                    continue

                writer.writerow({
                    **common_fields,
                    "comparison_name": name,
                    "priority": comparison.get("priority"),
                    "comparator": comparison.get("comparator"),
                    "effect_pp": comparison.get("effect_pp"),
                    "ci_lower_pp": comparison.get("ci_lower_pp"),
                    "ci_upper_pp": comparison.get("ci_upper_pp"),
                    "verdict": comparison.get("verdict"),
                    "inference_status": comparison.get(
                        "inference_status"
                    ),
                    "contributing_tasks": comparison.get(
                        "contributing_tasks"
                    ),
                    "matched_pairs": comparison.get("matched_pairs"),
                    "scheduled_pairs": comparison.get("scheduled_pairs"),
                    "excluded_pairs": comparison.get("excluded_pairs"),
                    "pair_coverage": comparison.get("pair_coverage"),
                    "condition_coverage": json.dumps(
                        comparison.get("condition_coverage", {}),
                        ensure_ascii=False,
                    ),
                    "exclusions_by_reason": json.dumps(
                        comparison.get("exclusions_by_reason", {}),
                        ensure_ascii=False,
                    ),
                })

    return output_path

