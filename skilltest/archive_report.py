import json
from pathlib import Path
from datetime import datetime
from skilltest.paths import get_default_runs_dir
from rich import box
from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from skilltest.charts import (
    PROVIDER_COLORS,
    DEFAULT_PROVIDER_COLOR,
    format_tokens,
)

CONDITIONS = ("baseline", "skill", "control")
NARROW_WIDTH = 100


# ------------------------------------------------------------
# Loading and discovery
# ------------------------------------------------------------

def load_json(path):
    try:
        with Path(path).open(encoding="utf-8") as file:
            return json.load(file)
    except (OSError, ValueError, TypeError):
        return {}



def parse_timestamp(value):
    if not isinstance(value, str) or not value.strip():
        return None

    try:
        return datetime.fromisoformat(
            value.strip().replace("Z", "+00:00")
        )
    except ValueError:
        return None


def timestamp_sort_key(value):
    parsed = parse_timestamp(value)

    if parsed is None:
        return (2, "")

    if parsed.tzinfo is not None:
        return (0, parsed.timestamp())

    # Keep timezone-naive timestamps separate rather than
    # assuming a timezone that the archive does not provide.
    return (1, parsed.isoformat())


def format_timestamp(value):
    parsed = parse_timestamp(value)

    if parsed is None:
        return "Unknown"

    return parsed.isoformat(timespec="seconds")


def end_to_end_outcome(record):
    explicit = record.get("end_to_end_success")

    if isinstance(explicit, bool):
        return explicit

    execution = record.get("agent_success")
    evaluation = record.get("evaluation_passed")

    if isinstance(execution, bool) and isinstance(evaluation, bool):
        return execution and evaluation

    return None

def discover_archive(runs_dir, provider=None, model=None):
    root = Path(runs_dir)
    runs = {}
    experiments = []
    missing_provider = 0
    missing_model = 0

    inventory = {
        "experiment_directories": 0,
        "experiment_records": 0,
        "manifests": 0,
        "result_files": 0,
        "prompts": 0,
        "workspaces": 0,
    }

    issues = {
        "missing_results": [],
        "unreadable_results": [],
        "duplicate_run_ids": [],
        "invalid_experiments": [],
    }

    experiments_dir = root / "experiments"

    # Count physical artifacts independently of metadata references.
    if (
        experiments_dir.exists()
        and not experiments_dir.is_symlink()
    ):
        for directory in experiments_dir.iterdir():
            if not directory.is_dir() or directory.is_symlink():
                continue

            inventory["experiment_directories"] += 1

            experiment_record = directory / "experiment.json"
            manifest = directory / "experiment_manifest.json"

            inventory["experiment_records"] += (
                experiment_record.is_file()
                and not experiment_record.is_symlink()
            )
            inventory["manifests"] += (
                manifest.is_file()
                and not manifest.is_symlink()
            )

    if root.exists():
        inventory["result_files"] = sum(
            path.is_file() and not path.is_symlink()
            for path in root.rglob("result.json")
        )
        inventory["prompts"] = sum(
            path.is_file() and not path.is_symlink()
            for path in root.rglob("prompt.txt")
        )
        inventory["workspaces"] = sum(
            path.is_dir() and not path.is_symlink()
            for path in root.rglob("workspace")
        )

    def validate_archive_file(path):
        try:
            path = Path(path)

            if path.is_symlink():
                return None

            resolved = path.resolve(strict=True)

            if not resolved.is_relative_to(root.resolve()):
                return None

            if not resolved.is_file():
                return None

            return resolved

        except (OSError, RuntimeError, ValueError):
            return None

    def resolve_result_path(value, experiment_dir, run_id):
        if isinstance(value, (str, Path)) and value:
            try:
                candidate = Path(value)
            except (TypeError, ValueError, OSError):
                candidate = None

            if candidate is not None:

                candidates = (
                    (candidate,)
                    if candidate.is_absolute()
                    else (
                        candidate,
                        experiment_dir / candidate,
                        root / candidate,
                    )
                )

            for option in candidates:
                resolved = validate_archive_file(option)

                if resolved is not None:
                    return resolved

        fallback = (
            experiment_dir / "runs" / str(run_id) / "result.json"
        )

        return validate_archive_file(fallback)

    def normalize_run_id(value, fallback):
        if isinstance(value, str) and value.strip():
            return value

        return fallback

    def add_run(run_id, record):
        if run_id in runs:
            issues["duplicate_run_ids"].append(str(run_id))
            return

        runs[run_id] = record

    # Discover experiment records and their nested runs.
    if experiments_dir.exists():
        for directory in sorted(experiments_dir.iterdir()):
            if not directory.is_dir() or directory.is_symlink():
                continue

            experiment_path = directory / "experiment.json"
            validated_experiment_path = validate_archive_file(
                experiment_path
            )
            experiment = (
                load_json(validated_experiment_path)
                if validated_experiment_path is not None
                else {}
            )

            if not isinstance(experiment, dict) or not experiment:
                issues["invalid_experiments"].append(str(experiment_path))
                continue

            experiment_provider = experiment.get("provider")
            experiment_model = experiment.get("model")
            experiment_runs = experiment.get("runs", [])

            if not isinstance(experiment_runs, list):
                experiment_runs = []

            manifest_path = validate_archive_file(
                directory / "experiment_manifest.json"
            )
            manifest = (
                load_json(manifest_path)
                if manifest_path is not None
                else {}
            )

            if not isinstance(manifest, dict):
                manifest = {}

            experiment_dates = []

            for run in experiment_runs:
                if not isinstance(run, dict):
                    continue

                run_id = run.get("run_id")
                result_path = resolve_result_path(
                    run.get("result_file"),
                    directory,
                    run_id,
                )

                if result_path is None or not result_path.is_file():
                    issues["missing_results"].append({
                        "run_id": run_id or "Unknown",
                        "path": (
                            str(result_path)
                            if result_path is not None
                            else str(
                                directory / "runs" / str(run_id) / "result.json"
                            )
                        ),
                    })
                    continue

                record = load_json(result_path)

                if not isinstance(record, dict) or not record:
                    issues["unreadable_results"].append({
                        "run_id": run_id or "Unknown",
                        "path": str(result_path),
                    })
                    continue

                actual_run_id = normalize_run_id(
                    record.get("run_id") or run_id,
                    result_path.parent.name,
                )

                agent = record.get("agent_result") or {}
                if not isinstance(agent, dict):
                    agent = {}

                started_at = record.get("started_at")

                if started_at and timestamp_sort_key(started_at)[0] != 2:
                    experiment_dates.append(started_at)

                record = {
                    **record,
                    "run_id": actual_run_id,
                    "provider": (
                        record.get("provider") or experiment_provider
                    ),
                    "model": record.get("model") or experiment_model,
                    "condition": (
                        record.get("condition") or run.get("condition")
                    ),
                    "_source": "experiment",
                    "_experiment_id": (
                        experiment.get("experiment_id") or directory.name
                    ),
                    "_experiment_directory": directory.name,
                    "_result_file": str(result_path),
                    "_input_tokens": agent.get("input_tokens"),
                    "_output_tokens": agent.get("output_tokens"),
                    "_total_tokens": agent.get("total_tokens"),
                }

                # Experiment metadata is authoritative for fields that may
                # not be present in older or incomplete result.json files.
                metadata_fields = (
                    "task_id",
                    "repetition",
                    "observation_valid",
                    "failure_stage",
                    "evaluation_failure_category",
                    "fatal_error",
                    "failure_category",
                    "end_to_end_success",
                )

                for field in metadata_fields:
                    if field in run and (
                        field not in record or record[field] is None
                    ):
                        record[field] = run[field]

                # Older experiments predate observation validity metadata.
                record.setdefault("observation_valid", True)

                # A malformed validity value must not be counted as valid.
                if not isinstance(record["observation_valid"], bool):
                    record["observation_valid"] = False

                add_run(actual_run_id, record)

            experiment_tasks = (
                experiment.get("tasks")
                if isinstance(experiment.get("tasks"), list)
                else []
            )

            experiment_type = experiment.get("experiment_type")
            if experiment_type not in {"single", "suite"}:
                experiment_type = "suite" if experiment_tasks else "single"

            task_label = (
                f"Suite ({len(experiment_tasks)} tasks)"
                if experiment_type == "suite"
                else experiment.get("task_id") or "Unknown"
            )

            experiments.append({
                "id": experiment.get("experiment_id") or directory.name,
                "task": task_label,
                "provider": experiment_provider or "Unknown",
                "model": experiment_model or "Unknown",
                "repetitions": experiment.get("repetitions"),
                "run_count": sum(
                    isinstance(run, dict)
                    for run in experiment_runs
                ),
                "status": manifest.get("status", "Unknown"),
                "started_at": (
                    min(experiment_dates, key=timestamp_sort_key)
                    if experiment_dates else None
                ),
                "_directory_name": directory.name,
                "experiment_type": experiment_type,
                "tasks": experiment_tasks,
            })

    # Discover standalone runs only at the root level.
    # Nested experiment runs are intentionally excluded here.
    if root.exists():
        for directory in sorted(root.iterdir()):
            if (not directory.is_dir() or directory.is_symlink() or directory.name == "experiments"):
                continue

            result_path = validate_archive_file(
                directory / "result.json"
            )
            if result_path is None:
                continue

            record = load_json(result_path)

            if not isinstance(record, dict) or not record:
                issues["unreadable_results"].append({
                    "run_id": directory.name,
                    "path": str(result_path),
                })
                continue

            run_id = normalize_run_id(
                record.get("run_id"),
                directory.name,
            )
            agent = record.get("agent_result") or {}

            if not isinstance(agent, dict):
                agent = {}

            record = {
                **record,
                "_source": "standalone",
                "_experiment_id": None,
                "_result_file": str(result_path),
                "_input_tokens": agent.get("input_tokens"),
                "_output_tokens": agent.get("output_tokens"),
                "_total_tokens": agent.get("total_tokens"),
            }

            add_run(run_id, record)

    # Count missing metadata before applying filters.
    for record in runs.values():
        if not record.get("provider"):
            missing_provider += 1
        if not record.get("model"):
            missing_model += 1

    # Exact filters. Unknown metadata is not guessed.
    filtered = {}

    for run_id, record in runs.items():
        if provider and record.get("provider") != provider:
            continue

        if model and record.get("model") != model:
            continue

        filtered[run_id] = record

    if provider or model:
        matching_experiment_directories = {
            record.get("_experiment_directory")
            for record in filtered.values()
            if record.get("_experiment_directory") is not None
        }

        experiments = [
            item for item in experiments
            if item["_directory_name"] in matching_experiment_directories
        ]

    for item in experiments:
        item.pop("_directory_name", None)

    return {
        "runs": filtered,
        "experiments": experiments,
        "missing_provider": missing_provider,
        "missing_model": missing_model,
        "total_discovered": len(runs),
        "inventory": inventory,
        "issues": issues,
    }


# ------------------------------------------------------------
# Statistics
# ------------------------------------------------------------

def calculate_summary(runs):
    records = list(runs.values())

    def token_total(field):
        values = [
            record[field]
            for record in records
            if isinstance(record.get(field), (int, float))
            and not isinstance(record.get(field), bool)
        ]
        return sum(values) if values else None

    execution_outcomes = [
        record.get("agent_success")
        for record in records
        if isinstance(record.get("agent_success"), bool)
    ]

    evaluated = [
        record for record in records
        if isinstance(record.get("evaluation_passed"), bool)
    ]

    evaluation_passed = sum(
        record["evaluation_passed"] is True
        for record in evaluated
    )

    end_to_end_outcomes = []

    for record in records:
        explicit = record.get("end_to_end_success")

        if isinstance(explicit, bool):
            end_to_end_outcomes.append(explicit)
            continue

        if explicit is not None:
            continue

        agent_success = record.get("agent_success")
        evaluation_passed_value = record.get("evaluation_passed")

        if (
            isinstance(agent_success, bool)
            and isinstance(evaluation_passed_value, bool)
        ):
            end_to_end_outcomes.append(
                agent_success and evaluation_passed_value
            )

    durations = []
    for record in records:
        agent_result = record.get("agent_result")
        if isinstance(agent_result, dict):
            value = agent_result.get("duration_seconds")
            if (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
            ):
                durations.append(value)

    valid_records = [
        record for record in records
        if record.get("observation_valid", True) is True
    ]

    invalid_records = [
        record for record in records
        if record.get("observation_valid", True) is not True
    ]

    valid_passes = sum(
        end_to_end_outcome(record) is True
        for record in valid_records
    )

    invalid_categories = {}
    for record in invalid_records:
        category = (
            record.get("failure_category")
            or record.get("evaluation_failure_category")
            or record.get("failure_stage")
            or "unknown"
        )
        invalid_categories[category] = (
            invalid_categories.get(category, 0) + 1
        )

    def grouped_summary(field):
        groups = {}

        for record in records:
            value = record.get(field)
            if value is None or value == "":
                value = "Unknown"

            group = groups.setdefault(value, {
                "observations": 0,
                "valid_observations": 0,
                "invalid_observations": 0,
                "valid_observation_passes": 0,
            })

            group["observations"] += 1

            if record.get("observation_valid", True) is True:
                group["valid_observations"] += 1
                group["valid_observation_passes"] += (
                    end_to_end_outcome(record) is True
                )
            else:
                group["invalid_observations"] += 1

        for group in groups.values():
            denominator = group["valid_observations"]
            group["valid_observation_pass_rate"] = (
                group["valid_observation_passes"] / denominator
                if denominator else None
            )

        return groups

    valid_count = len(valid_records)

    return {
        # Existing fields: preserve their original meanings.
        "runs": len(records),
        "execution_successes": sum(
            outcome is True for outcome in execution_outcomes
        ),
        "execution_evaluated": len(execution_outcomes),
        "evaluation_passed": evaluation_passed,
        "evaluated": len(evaluated),
        "end_to_end": sum(
            outcome is True for outcome in end_to_end_outcomes
        ),
        "end_to_end_evaluated": len(end_to_end_outcomes),
        "input_tokens": token_total("_input_tokens"),
        "output_tokens": token_total("_output_tokens"),
        "total_tokens": token_total("_total_tokens"),
        "average_duration": (
            sum(durations) / len(durations) if durations else None
        ),

        # New validity-aware archive metrics.
        "valid_observations": valid_count,
        "invalid_observations": len(invalid_records),
        "valid_observation_passes": valid_passes,
        "valid_observation_pass_rate": (
            valid_passes / valid_count if valid_count else None
        ),
        "invalid_observation_categories": invalid_categories,

        # Descriptive breakdowns, not statistical comparisons.
        "by_condition": grouped_summary("condition"),
        "by_provider": grouped_summary("provider"),
        "by_model": grouped_summary("model"),
        "by_task": grouped_summary("task_id"),
    }


# ------------------------------------------------------------
# Layout helpers
# ------------------------------------------------------------

def make_table(columns):
    table = Table(expand=True, box=box.SIMPLE_HEAD, padding=(0, 1))

    for name, options in columns:
        table.add_column(name, **options)

    return table


def section(title, content, color="cyan"):
    return Panel(
        content,
        title=f"[bold]{title}[/bold]",
        title_align="left",
        border_style=color,
        box=box.ROUNDED,
        padding=(0, 1),
    )


def build_badge(label, color):
    return Text(f" {label} ", style=f"bold black on {color}")


def equalize_heights(console, panels, width):
    """Make panels in one row the same height so borders line up."""
    options = console.options.update_width(max(width, 10))
    height = max(
        len(console.render_lines(p, options, pad=False)) for p in panels
    )
    for p in panels:
        p.height = height


def grid_row(console, left, right, narrow, inner_width):
    """Two panels side by side, or stacked when the terminal is narrow."""
    if narrow:
        return Group(left, right)

    equalize_heights(console, [left, right], inner_width // 2 - 1)

    row = Table.grid(expand=True, padding=(0, 1))
    row.add_column(ratio=1)
    row.add_column(ratio=1)
    row.add_row(left, right)
    return row


def rate_style(successes, total):
    if not total:
        return "dim"
    value = successes / total
    if value >= 0.8:
        return "green"
    if value >= 0.5:
        return "yellow"
    return "red"


# ------------------------------------------------------------
# Report sections
# ------------------------------------------------------------

def build_kpi_cards(summary, experiment_count, color):
    items = [
        ("Recorded runs", str(summary["runs"]), "bold cyan", "bright_black"),
        ("Experiments", str(experiment_count), "bold white", "bright_black"),
        (
            "Valid observations",
            str(summary["valid_observations"]),
            "bold green",
            "green",
        ),
        (
            "Invalid observations",
            str(summary["invalid_observations"]),
            "bold red",
            "red",
        ),
    ]

    return [
        Panel(
            Text(value, style=style, justify="center"),
            title=title,
            border_style=border,
            box=box.ROUNDED,
            padding=(0, 2),
            expand=True,
        )
        for title, value, style, border in items
    ]


def build_token_table(summary):
    table = make_table([
        ("Metric", {"style": "bold", "no_wrap": True}),
        ("Value", {"justify": "right"}),
    ])

    duration = summary["average_duration"]

    table.add_row("Input tokens", format_tokens(summary["input_tokens"]))
    table.add_row("Output tokens", format_tokens(summary["output_tokens"]))
    table.add_row(
        "Total tokens",
        Text(format_tokens(summary["total_tokens"]), style="bold"),
    )
    table.add_row(
        "Average agent duration",
        f"{duration:.2f}s" if duration is not None else "N/A",
    )

    return table



def build_success_table(summary):
    table = make_table([
        ("Outcome", {"style": "bold"}),
        ("Successful", {"justify": "right"}),
        ("Known outcomes", {"justify": "right"}),
        ("Success rate", {"justify": "right"}),
    ])

    metrics = [
        (
            "Execution",
            summary["execution_successes"],
            summary["execution_evaluated"],
        ),
        (
            "Evaluation",
            summary["evaluation_passed"],
            summary["evaluated"],
        ),
        (
            "End-to-end",
            summary["end_to_end"],
            summary["end_to_end_evaluated"],
        ),
        (
            "Valid observation E2E",
            summary["valid_observation_passes"],
            summary["valid_observations"],
        ),
    ]

    for label, successes, total in metrics:
        percentage = (
            f"{successes / total * 100:.1f}%"
            if total else "N/A"
        )

        table.add_row(
            label,
            str(successes),
            str(total),
            Text(
                percentage,
                style=rate_style(successes, total),
            ),
        )

    return table

def format_observation_group(group):
    rate = group["valid_observation_pass_rate"]
    return f"{rate * 100:.1f}%" if rate is not None else "N/A"


def build_grouped_observation_table(groups, group_label):
    table = make_table([
        (group_label, {"style": "bold", "overflow": "fold"}),
        ("Observations", {"justify": "right"}),
        ("Valid", {"justify": "right"}),
        ("Invalid", {"justify": "right"}),
        ("Valid E2E pass rate", {"justify": "right"}),
    ])

    if not groups:
        table.add_row("No data", "-", "-", "-", "N/A")
        return table

    for name, group in sorted(groups.items(), key=lambda item: str(item[0]).lower()):
        rate = group["valid_observation_pass_rate"]
        table.add_row(
            str(name),
            str(group["observations"]),
            str(group["valid_observations"]),
            str(group["invalid_observations"]),
            Text(
                format_observation_group(group),
                style=rate_style(
                    group["valid_observation_passes"],
                    group["valid_observations"],
                ),
            ),
        )

    return table


def build_observation_validity_table(summary):
    table = make_table([
        ("Metric", {"style": "bold"}),
        ("Value", {"justify": "right"}),
    ])

    rate = summary["valid_observation_pass_rate"]

    table.add_row("Valid observations", str(summary["valid_observations"]))
    table.add_row("Invalid observations", str(summary["invalid_observations"]))
    table.add_row(
        "Valid observation E2E passes",
        str(summary["valid_observation_passes"]),
    )
    table.add_row(
        "Valid observation pass rate",
        Text(
            f"{rate * 100:.1f}%" if rate is not None else "N/A",
            style=rate_style(
                summary["valid_observation_passes"],
                summary["valid_observations"],
            ),
        ),
    )

    categories = summary["invalid_observation_categories"]

    if categories:
        table.add_section()
        table.add_row(
            Text("Invalid categories", style="bold"),
            "",
        )
        for category, count in sorted(categories.items()):
            table.add_row(str(category), str(count))

    return table


def build_condition_summary(runs):
    groups = {}

    for record in runs.values():
        condition = record.get("condition") or "Unknown"

        group = groups.setdefault(condition, {
            "observations": 0,
            "valid_observations": 0,
            "invalid_observations": 0,
            "valid_observation_passes": 0,
            "tokens": 0,
        })

        group["observations"] += 1

        if record.get("observation_valid", True) is True:
            group["valid_observations"] += 1
            group["valid_observation_passes"] += (
                end_to_end_outcome(record) is True
            )
        else:
            group["invalid_observations"] += 1

        tokens = record.get("_total_tokens")
        if isinstance(tokens, (int, float)) and not isinstance(tokens, bool):
            group["tokens"] += tokens

    for group in groups.values():
        denominator = group["valid_observations"]
        group["valid_observation_pass_rate"] = (
            group["valid_observation_passes"] / denominator
            if denominator else None
        )

    table = make_table([
        ("Condition", {"style": "bold"}),
        ("Runs", {"justify": "right"}),
        ("Valid", {"justify": "right"}),
        ("Invalid", {"justify": "right"}),
        ("Valid E2E pass rate", {"justify": "right"}),
        ("Tokens", {"justify": "right"}),
    ])

    for condition in CONDITIONS:
        group = groups.pop(condition, None)
        if group is None:
            continue

        table.add_row(
            condition.capitalize(),
            str(group["observations"]),
            str(group["valid_observations"]),
            str(group["invalid_observations"]),
            Text(
                format_observation_group(group),
                style=rate_style(
                    group["valid_observation_passes"],
                    group["valid_observations"],
                ),
            ),
            format_tokens(group["tokens"]),
        )

    for condition, group in sorted(groups.items()):
        table.add_row(
            str(condition),
            str(group["observations"]),
            str(group["valid_observations"]),
            str(group["invalid_observations"]),
            Text(
                format_observation_group(group),
                style=rate_style(
                    group["valid_observation_passes"],
                    group["valid_observations"],
                ),
            ),
            format_tokens(group["tokens"]),
        )

    return table


def build_experiment_table(experiments):
    table = make_table([
        ("Date", {"no_wrap": True}),
        ("Experiment ID", {"style": "bold", "no_wrap": True}),
        ("Task", {"overflow": "fold"}),
        ("Provider", {}),
        ("Model", {"overflow": "fold"}),
        ("Runs", {"justify": "right"}),
        ("Status", {}),
    ])

    if not experiments:
        table.add_row(
            Text("No experiments recorded", style="dim"),
            "", "", "", "", "", "",
        )
        return table

    ordered = sorted(
        experiments,
        key=lambda item: timestamp_sort_key(item.get("started_at")),
    )

    for item in ordered:
        table.add_row(
            format_timestamp(item.get("started_at")),
            Text(str(item["id"])[:12]),
            Text(str(item["task"])),
            Text(str(item["provider"])),
            Text(str(item["model"])),
            str(item["run_count"]),
            Text(str(item["status"])),
        )

    return table

def build_run_table(runs):
    table = make_table([
        ("Date", {"no_wrap": True}),
        ("Run ID", {"style": "bold", "no_wrap": True}),
        ("Source", {}),
        ("Task", {"overflow": "fold"}),
        ("Condition", {}),
        ("Provider", {}),
        ("Model", {"overflow": "fold"}),
        ("E2E", {"justify": "center", "no_wrap": True}),
    ])

    if not runs:
        table.add_row(
            Text("No runs recorded", style="dim"),
            "", "", "", "", "", "", "",
        )
        return table

    ordered = sorted(
        runs.items(),
        key=lambda item: (
            timestamp_sort_key(item[1].get("started_at")),
            str(item[0]),
        ),
    )

    for run_id, record in ordered:
        outcome = end_to_end_outcome(record)

        if outcome is True:
            outcome_label = Text("PASS", style="bold green")
        elif outcome is False:
            outcome_label = Text("FAIL", style="bold red")
        else:
            outcome_label = Text("Unknown", style="dim")

        table.add_row(
            format_timestamp(record.get("started_at")),
            Text(str(run_id)[:12]),
            Text(str(record.get("_source", "Unknown"))),
            Text(str(record.get("task_id", "Unknown"))),
            Text(str(record.get("condition") or "Unknown")),
            Text(str(record.get("provider") or "Unknown")),
            Text(str(record.get("model") or "Unknown")),
            outcome_label,
        )

    return table

def build_failure_table(runs):
    failures = {}

    for record in runs.values():
        category = (
            record.get("failure_category")
            or (record.get("agent_result") or {}).get("failure_category")
        )

        if category:
            failures[category] = failures.get(category, 0) + 1

    table = make_table([
        ("Failure category", {"style": "bold", "overflow": "fold"}),
        ("Occurrences", {"justify": "right"}),
    ])

    if not failures:
        table.add_row(
            Text("No categorized failures recorded", style="dim"),
            Text("0", style="dim"),
        )
    else:
        for category, count in sorted(failures.items()):
            table.add_row(
                Text(str(category), style="red"),
                Text(str(count), style="bold red"),
            )

    return table



def build_inventory_table(archive):
    inventory = archive["inventory"]

    table = make_table([
        ("Artifact", {"style": "bold"}),
        ("Count", {"justify": "right"}),
    ])

    labels = [
        ("Experiment directories", "experiment_directories"),
        ("Experiment records", "experiment_records"),
        ("Experiment manifests", "manifests"),
        ("Result files", "result_files"),
        ("Prompt files", "prompts"),
        ("Workspaces", "workspaces"),
    ]

    for label, key in labels:
        table.add_row(label, str(inventory.get(key, 0)))

    return table


def build_coverage(archive, run_count):
    notes = []
    runs = archive["runs"]
    issues = archive["issues"]

    missing_conditions = sum(
        not record.get("condition")
        for record in runs.values()
    )

    missing_timestamps = sum(
        parse_timestamp(record.get("started_at")) is None
        for record in runs.values()
    )

    if missing_conditions:
        notes.append(
            f"{missing_conditions} selected runs lack condition metadata; "
            "they are excluded from the three-condition comparison."
        )

    if missing_timestamps:
        notes.append(
            f"{missing_timestamps} selected runs have missing or invalid timestamps."
        )

    if archive["missing_provider"]:
        notes.append(
            f"{archive['missing_provider']} archive runs lack provider metadata."
        )

    if archive["missing_model"]:
        notes.append(
            f"{archive['missing_model']} archive runs lack model metadata."
        )

    if archive["total_discovered"] > run_count:
        notes.append(
            f"{archive['total_discovered'] - run_count} runs excluded by provider/model filters."
        )

    issue_labels = [
        ("Missing result files", "missing_results"),
        ("Unreadable result files", "unreadable_results"),
        ("Duplicate run IDs", "duplicate_run_ids"),
        ("Invalid experiment records", "invalid_experiments"),
    ]

    for label, key in issue_labels:
        count = len(issues.get(key, []))
        if count:
            notes.append(f"{count} {label.lower()} detected.")

    if notes:
        content = Group(
            Text("Selected-run coverage and archive-wide discovery checks",
                 style="dim"),
            *(Text(f"• {note}", style="yellow") for note in notes),
        )

        return Panel(
            content,
            title="[bold]Data coverage and discovery issues[/bold]",
            title_align="left",
            border_style="yellow",
            box=box.ROUNDED,
            padding=(0, 1),
        )

    return Panel(
        Text(
            "No missing metadata or discovery issues detected.",
            style="dim",
        ),
        title="[bold]Data coverage and discovery issues[/bold]",
        title_align="left",
        border_style="green",
        box=box.ROUNDED,
        padding=(0, 1),
    )

def build_header(provider, model, color):
    title = Text()
    title.append("All providers and models", style="bold white")

    if provider or model:
        title = Text()

        if provider:
            title.append_text(build_badge(str(provider).upper(), color))

        if model:
            title.append(f"  {model}", style="bold white")

    scope = []
    if provider:
        scope.append(f"Provider: {provider}")
    if model:
        scope.append(f"Model: {model}")

    subtitle = " · ".join(scope) if scope else "No filters applied"

    return Group(title, Text(subtitle, style="dim"))


# ------------------------------------------------------------
# Main report
# ------------------------------------------------------------

def display_archive_report(
    runs_dir=None,
    provider=None,
    model=None,
    console=None,
):
    console = console or Console()

    if runs_dir is None:
        runs_dir = get_default_runs_dir()

    archive = discover_archive(
        runs_dir,
        provider=provider,
        model=model,
    )

    runs = archive["runs"]
    experiments = archive["experiments"]
    summary = calculate_summary(runs)

    color = (
        PROVIDER_COLORS.get(str(provider).lower(), DEFAULT_PROVIDER_COLOR)
        if provider
        else DEFAULT_PROVIDER_COLOR
    )

    narrow = console.width < NARROW_WIDTH
    inner = console.width - 6  # outer border + padding

    cards = build_kpi_cards(summary, len(experiments), color)

    if narrow:
        kpis = Group(*cards)
    else:
        kpis = Table.grid(expand=True, padding=(0, 1))
        for _ in cards:
            kpis.add_column(ratio=1)
        kpis.add_row(*cards)

    tokens = section("Token consumption", build_token_table(summary), color)
    failures = section("Failure overview", build_failure_table(runs), "red")

    body = Group(
        build_header(provider, model, color),
        Text(""),
        kpis,
        Text(""),
        section("Overall success rates", build_success_table(summary)),
        section(
            "Observation validity",
            build_observation_validity_table(summary),
        ),
        grid_row(
            console,
            section(
                "Provider breakdown",
                build_grouped_observation_table(
                    summary["by_provider"],
                    "Provider",
                ),
            ),
            section(
                "Model breakdown",
                build_grouped_observation_table(
                    summary["by_model"],
                    "Model",
                ),
            ),
            narrow,
            inner,
        ),
        section(
            "Task breakdown",
            build_grouped_observation_table(
                summary["by_task"],
                "Task",
            ),
        ),
        grid_row(console, tokens, failures, narrow, inner),
        section("Condition breakdown", build_condition_summary(runs)),
        section(
            "Experiment history (chronological)",
            build_experiment_table(experiments),
        ),
        section(
            "Standalone and experiment run history (chronological)",
            build_run_table(runs),
        ),
        section(
            "Archive-wide artifact inventory",
            build_inventory_table(archive),
        ),
        Text(""),
        build_coverage(archive, len(runs)),
    )

    console.print(
        Panel(
            body,
            title="[bold cyan]SKILLTEST GLOBAL ARCHIVE[/bold cyan]",
            border_style=color,
            box=box.DOUBLE,
            padding=(1, 2),
        )
    )

    return archive