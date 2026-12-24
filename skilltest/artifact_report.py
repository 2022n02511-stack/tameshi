import json
from pathlib import Path

from rich import box
from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from skilltest.statistical_comparison import (
    build_statistical_comparison as calculate_statistical_comparison,
)
from skilltest.charts import PROVIDER_COLORS, DEFAULT_PROVIDER_COLOR


NARROW_WIDTH = 100

CONDITION_COLORS = {
    "baseline": "white",
    "control": "magenta",
}


# ------------------------------------------------------------
# Data loading
# ------------------------------------------------------------


def load_json(path):
    try:
        with Path(path).open(encoding="utf-8") as file:
            data = json.load(file)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        return {}


def find_experiment(runs_dir, experiment_id):
    root = Path(runs_dir).resolve()
    base = root / "experiments" / str(experiment_id)

    try:
        base = base.resolve(strict=True)
        if not base.is_relative_to(root) or not base.is_dir():
            raise ValueError
    except (OSError, RuntimeError, ValueError):
        raise ValueError(
            f"Experiment not found: {experiment_id}"
        ) from None

    manifest = base / "experiment.json"

    try:
        manifest = manifest.resolve(strict=True)
        if not manifest.is_relative_to(base) or not manifest.is_file():
            raise ValueError
    except (OSError, RuntimeError, ValueError):
        raise ValueError(
            f"Experiment not found: {experiment_id}"
        ) from None

    record = load_json(manifest)
    if not record:
        raise ValueError(f"Experiment not found: {experiment_id}")

    return base, record


def find_run(runs_dir, run_id):
    root = Path(runs_dir).resolve()

    matches = list(root.rglob(f"{run_id}/result.json"))

    if not matches:
        for path in root.rglob("result.json"):
            record = load_json(path)
            if record.get("run_id") == run_id:
                matches.append(path)

    for path in matches:
        try:
            resolved = path.resolve(strict=True)
            if not resolved.is_relative_to(root) or not resolved.is_file():
                continue

            record = load_json(resolved)
            if record:
                return resolved.parent, record
        except (OSError, RuntimeError, ValueError):
            continue

    raise ValueError(f"Run not found: {run_id}")



# ------------------------------------------------------------
# Formatting helpers
# ------------------------------------------------------------

def value_or_na(value):
    return str(value) if value is not None else "N/A"


def cell(value, style=None):
    """Plain-text table cell (never parsed as markup). Colors booleans."""
    if value is True:
        return Text("True", style="green")
    if value is False:
        return Text("False", style="red")
    if value is None:
        return Text("N/A", style="dim")
    return Text(str(value), style=style or "")


def format_tokens(value):
    if value is None:
        return "N/A"
    try:
        return f"{value:,}"
    except (TypeError, ValueError):
        return str(value)


def truncate(value, limit=500):
    """Shorten long text. limit=None means show everything."""
    if value is None:
        return "N/A"

    value = str(value)

    if limit is None or len(value) <= limit:
        return value

    return value[:limit] + "\n... [truncated]"


def condition_color(condition, provider_color):
    condition = str(condition).lower()
    if condition == "skill":
        return provider_color
    return CONDITION_COLORS.get(condition, "cyan")


def make_table(columns):
    table = Table(
        expand=True,
        box=box.SIMPLE_HEAD,
        padding=(0, 1),
    )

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


# ------------------------------------------------------------
# Layout helpers
# ------------------------------------------------------------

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


def build_badge(label, color):
    return Text(f" {label} ", style=f"bold black on {color}")


# ------------------------------------------------------------
# Experiment configuration
# ------------------------------------------------------------

def build_experiment_overview(experiment, manifest):
    table = make_table([
        ("Property", {"style": "bold", "no_wrap": True}),
        ("Value", {"overflow": "fold"}),
    ])

    tasks = experiment.get("tasks")
    if not isinstance(tasks, list):
        tasks = []

    experiment_type = experiment.get("experiment_type")
    if experiment_type not in {"single", "suite"}:
        experiment_type = "suite" if tasks else "single"

    fields = [
        ("Experiment ID", experiment.get("experiment_id")),
        ("Experiment Type", experiment_type.capitalize()),
    ]

    if experiment_type == "suite":
        fields.append(("Task Count", len(tasks)))
    else:
        fields.append(("Task", experiment.get("task_id")))

    fields.extend([
        ("Provider", experiment.get("provider")),
        ("Model", experiment.get("model")),
        ("Status", manifest.get("status", "Unknown")),
        ("Repetitions", experiment.get("repetitions")),
        ("Random seed", experiment.get("seed")),
        ("Skill file", experiment.get("skill_file")),
        ("Control file", experiment.get("control_file")),
    ])

    for key, value in fields:
        table.add_row(key, cell(value))

    return table


def build_execution_order(experiment):
    table = make_table([
        ("Trial", {"justify": "right"}),
        ("Condition", {}),
        ("Run ID", {"overflow": "fold"}),
    ])

    for item in experiment.get("execution_order", []):
        table.add_row(
            cell(item.get("trial", "N/A")),
            cell(str(item.get("condition", "N/A")).capitalize()),
            cell(item.get("run_id", "N/A")),
        )

    return table


def build_condition_summary(experiment):
    table = make_table([
        ("Condition", {"style": "bold"}),
        ("Runs", {"justify": "right"}),
        ("Execution", {"justify": "right"}),
        ("Evaluation", {"justify": "right"}),
        ("E2E", {"justify": "right"}),
        ("Tokens", {"justify": "right"}),
    ])

    summary = experiment.get("summary", {})

    for condition in ("baseline", "skill", "control"):
        item = summary.get(condition, {})
        total = item.get("total_runs", 0)

        table.add_row(
            condition.capitalize(),
            str(total),
            f"{item.get('execution_successes', 0)}/{total}",
            f"{item.get('evaluation_passed_runs', 0)}/"
            f"{item.get('evaluated_runs', 0)}",
            f"{item.get('end_to_end_successes', 0)}/{total}",
            format_tokens(item.get("total_tokens")),
        )

    return table

def build_task_summary(experiment):
    table = make_table([
        ("Task", {"style": "bold", "overflow": "fold"}),
        ("Condition", {}),
        ("Scheduled", {"justify": "right"}),
        ("Valid", {"justify": "right"}),
        ("Invalid", {"justify": "right"}),
        ("Coverage", {"justify": "right"}),
        ("Pass rate", {"justify": "right"}),
    ])

    tasks = experiment.get("tasks", [])
    if not isinstance(tasks, list):
        tasks = []

    for task in tasks:
        if not isinstance(task, dict):
            continue

        task_id = task.get("task_id", "Unknown")
        summary = task.get("summary", {})
        if not isinstance(summary, dict):
            continue

        for condition in ("baseline", "skill", "control"):
            item = summary.get(condition, {})
            if not isinstance(item, dict):
                item = {}

            coverage = item.get("observation_coverage")
            pass_rate = item.get("valid_observation_pass_rate")

            table.add_row(
                cell(task_id),
                condition.capitalize(),
                str(item.get("scheduled_runs", 0)),
                str(item.get("valid_observations", 0)),
                str(item.get("invalid_observations", 0)),
                (
                    f"{coverage:.1%}"
                    if isinstance(coverage, (int, float))
                    else "N/A"
                ),
                (
                    f"{pass_rate:.1%}"
                    if isinstance(pass_rate, (int, float))
                    else "N/A"
                ),
            )

    return table

def build_statistical_comparison_panel(experiment):
    """Render shared statistical comparison results for an experiment."""
    comparison = calculate_statistical_comparison(experiment)

    if comparison.get("status") != "available":
        reason = comparison.get(
            "unavailable_reason",
            "Statistical comparison is unavailable.",
        )
        return section(
            "Statistical comparison",
            Text(str(reason), style="yellow"),
            "yellow",
        )

    def display(value, suffix=""):
        if value is None:
            return "N/A"
        return f"{value}{suffix}"

    def percentage(value):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
        ):
            return "N/A"
        return f"{value * 100:.1f}%"

    def effect(value):
        return display(
            f"{value:.2f}" if isinstance(value, (int, float))
            and not isinstance(value, bool) else value,
            " pp" if value is not None else "",
        )

    panels = []

    comparisons = comparison.get("comparisons", {})
    if not isinstance(comparisons, dict):
        comparisons = {}

    for name, result in comparisons.items():
        if not isinstance(result, dict):
            continue

        table = make_table([
            ("Metric", {"style": "bold"}),
            ("Value", {"overflow": "fold"}),
        ])

        lower = result.get("ci_lower_pp")
        upper = result.get("ci_upper_pp")

        ci = (
            f"[{lower:.2f}, {upper:.2f}] pp"
            if all(
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                for value in (lower, upper)
            )
            else "N/A"
        )

        verdict = str(result.get("verdict", "inconclusive"))
        verdict_color = {
            "helped": "green",
            "hurt": "red",
            "inconclusive": "yellow",
        }.get(verdict, "white")

        fields = [
            ("Priority", result.get("priority")),
            ("Comparator", result.get("comparator")),
            ("Effect", effect(result.get("effect_pp"))),
            ("95% confidence interval", ci),
            ("Verdict", Text(verdict.capitalize(), style=verdict_color)),
            ("Inference status", result.get("inference_status")),
            ("Contributing tasks", result.get("contributing_tasks")),
            ("Matched pairs", result.get("matched_pairs")),
            ("Scheduled pairs", result.get("scheduled_pairs")),
            ("Excluded pairs", result.get("excluded_pairs")),
            ("Pair coverage", percentage(result.get("pair_coverage"))),
        ]

        for label, value in fields:
            table.add_row(label, cell(value))

        details = [table]

        # Pair exclusions.
        exclusions = result.get("exclusions_by_reason", {})
        if isinstance(exclusions, dict) and exclusions:
            exclusion_table = make_table([
                ("Exclusion reason", {"style": "bold"}),
                ("Count", {"justify": "right"}),
            ])

            for reason, count in sorted(exclusions.items()):
                exclusion_table.add_row(str(reason), cell(count))

            details.append(
                section("Excluded pairs", exclusion_table, "yellow")
            )

        # Condition-specific observation coverage.
        coverage = result.get("condition_coverage", {})
        if isinstance(coverage, dict) and coverage:
            coverage_table = make_table([
                ("Condition", {"style": "bold"}),
                ("Scheduled", {"justify": "right"}),
                ("Valid", {"justify": "right"}),
                ("Invalid", {"justify": "right"}),
                ("Missing", {"justify": "right"}),
                ("Coverage", {"justify": "right"}),
            ])

            for condition, metrics in sorted(coverage.items()):
                if not isinstance(metrics, dict):
                    continue

                coverage_table.add_row(
                    str(condition),
                    cell(metrics.get("scheduled")),
                    cell(metrics.get("valid")),
                    cell(metrics.get("invalid")),
                    cell(metrics.get("missing")),
                    percentage(metrics.get("valid_coverage")),
                )

            details.append(
                section("Condition coverage", coverage_table)
            )

        # Task-level results are particularly important when the
        # number of contributing tasks is below the inference threshold.
        per_task = result.get("per_task", [])
        if isinstance(per_task, list) and per_task:
            task_table = make_table([
                ("Task", {"style": "bold", "overflow": "fold"}),
                ("Effect", {"justify": "right"}),
                ("Matched pairs", {"justify": "right"}),
            ])

            for item in per_task:
                if not isinstance(item, dict):
                    continue

                task_table.add_row(
                    cell(item.get("task_id")),
                    cell(effect(item.get("effect_pp"))),
                    cell(item.get("matched_pairs")),
                )

            details.append(section("Per-task results", task_table))

        panels.append(
            section(
                name.replace("_", " ").title(),
                Group(*details),
            )
        )

    if not panels:
        return section(
            "Statistical comparison",
            Text("No comparison results are available.", style="dim"),
        )

    method = comparison.get("method", "Unknown")
    resamples = comparison.get("bootstrap_resamples", "N/A")

    return section(
        "Statistical comparison",
        Group(
            Text(
                f"Method: {method} · "
                f"Confidence: 95% · "
                f"Bootstrap resamples: {resamples}",
                style="dim",
            ),
            Text("Tasks are equally weighted.", style="dim"),
            *panels,
        ),
    )

# ------------------------------------------------------------
# Artifact inventory
# ------------------------------------------------------------

def build_artifact_inventory(experiment_dir):
    table = make_table([
        ("Artifact", {"style": "bold", "no_wrap": True}),
        ("Status", {"no_wrap": True}),
        ("Location", {"overflow": "fold"}),
    ])

    paths = [
        ("Experiment record", experiment_dir / "experiment.json"),
        ("Experiment manifest", experiment_dir / "experiment_manifest.json"),
    ]

    runs_dir = experiment_dir / "runs"

    if runs_dir.exists():
        for run_dir in sorted(runs_dir.iterdir()):
            if not run_dir.is_dir():
                continue

            short = run_dir.name[:12]
            paths.extend([
                (f"Prompt · {short}", run_dir / "prompt.txt"),
                (f"Result · {short}", run_dir / "result.json"),
                (f"Workspace · {short}", run_dir / "workspace"),
            ])

    for name, path in paths:
        table.add_row(
            name,
            Text("Present", style="green")
            if path.exists()
            else Text("Missing", style="dim"),
            Text(str(path)),
        )

    return table


# ------------------------------------------------------------
# Individual run details
# ------------------------------------------------------------

def build_run_overview(record):
    table = make_table([
        ("Property", {"style": "bold", "no_wrap": True}),
        ("Value", {"overflow": "fold"}),
    ])

    fields = [
        ("Run ID", record.get("run_id")),
        ("Task", record.get("task_id")),
        ("Provider", record.get("provider")),
        ("Model", record.get("model")),
        ("Condition", record.get("condition")),
        ("Started at", record.get("started_at")),
        ("Agent success", record.get("agent_success")),
        ("Evaluation passed", record.get("evaluation_passed")),
        ("Evaluation skipped", record.get("evaluation_skipped")),
        ("End-to-end success", record.get("end_to_end_success")),
        ("Failure category", record.get("failure_category")),
        ("Workspace", record.get("workspace")),
    ]

    for key, value in fields:
        table.add_row(key, cell(value))

    return table


def build_agent_details(record):
    agent = record.get("agent_result") or {}
    duration = agent.get("duration_seconds")

    table = make_table([
        ("Metric", {"style": "bold", "no_wrap": True}),
        ("Value", {"justify": "right", "overflow": "fold"}),
    ])

    fields = [
        ("Execution success", agent.get("success")),
        ("Input tokens", format_tokens(agent.get("input_tokens"))),
        ("Output tokens", format_tokens(agent.get("output_tokens"))),
        ("Total tokens", format_tokens(agent.get("total_tokens"))),
        (
            "Duration",
            f"{duration:.3f}s"
            if isinstance(duration, (int, float))
            else "N/A",
        ),
        ("Failure category", agent.get("failure_category")),
    ]

    for key, value in fields:
        table.add_row(key, cell(value))

    return table



def build_tool_calls(record, full=False):
    agent_result = record.get("agent_result")
    if not isinstance(agent_result, dict):
        agent_result = {}

    calls = agent_result.get("tool_calls")
    if not isinstance(calls, list):
        calls = []

    calls = [call for call in calls if isinstance(call, dict)]

    if not calls:
        return Text("No tool calls recorded.", style="dim")

    panels = []

    for index, call in enumerate(calls, 1):
        arguments = json.dumps(
            call.get("arguments", {}),
            indent=2,
            ensure_ascii=False,
            default=str,
        )

        success = call.get("success", "N/A")
        error = call.get("error")

        meta = Text()
        meta.append("Success   ", style="bold")
        meta.append_text(cell(success))
        meta.append("\nDuration  ", style="bold")
        meta.append(f"{call.get('duration_seconds', 'N/A')}s")
        meta.append("\nError     ", style="bold")
        meta.append(str(error or "None"), style="red" if error else "dim")

        content = Group(
            meta,
            Text("Arguments", style="bold"),
            Text(
                truncate(arguments, None if full else 500),
                overflow="fold",
            ),
        )

        ok = call.get("success") is not False and not error

        panels.append(
            Panel(
                content,
                title=f"Tool call {index}: {call.get('name', 'Unknown')}",
                title_align="left",
                border_style="green" if ok else "red",
                box=box.ROUNDED,
                padding=(0, 1),
            )
        )

    return Group(*panels)


def build_evaluation(record, full=False):
    output = record.get("evaluation_output") or "No evaluator output recorded."
    error = record.get("evaluation_error")

    return Group(
        Text(
            truncate(output, None if full else 3000),
            overflow="fold",
        ),
        Text(
            f"\nEvaluator error: {error or 'None'}",
            style="red" if error else "dim",
        ),
    )


def build_prompt(run_dir, full=False):
    try:
        root = Path(run_dir).resolve(strict=True)
        path = (root / "prompt.txt").resolve(strict=True)

        if not path.is_relative_to(root) or not path.is_file():
            return Text("Prompt artifact not found.", style="dim")

        prompt = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return Text("Prompt artifact not found.", style="dim")
    except (OSError, RuntimeError, ValueError, UnicodeDecodeError):
        return Text("Prompt artifact could not be read.", style="red")

    return Text(
        truncate(prompt, None if full else 3000),
        overflow="fold",
    )


def build_agent_response(record, full=False):
    agent_result = record.get("agent_result")
    if not isinstance(agent_result, dict):
        agent_result = {}

    response = agent_result.get("response")

    return Text(
        truncate(response, None if full else 3000),
        overflow="fold",
    )



def build_run_body(console, record, run_dir, full, narrow, inner):
    """All sections of one run, in the same order for every report."""
    top = grid_row(
        console,
        section("Run overview", build_run_overview(record)),
        section("Agent metrics", build_agent_details(record)),
        narrow,
        inner,
    )

    return Group(
        top,
        section("Prompt sent to agent", build_prompt(run_dir, full)),
        section("Agent response", build_agent_response(record, full)),
        section("Tool activity", build_tool_calls(record, full)),
        section("Evaluator output", build_evaluation(record, full)),
    )


def build_run_header(record, provider_color):
    condition = str(record.get("condition", "Unknown"))
    color = condition_color(condition, provider_color)

    title = Text()
    title.append_text(build_badge(condition.upper(), color))
    title.append(f"   {record.get('task_id', '')}", style="bold white")

    meta = Text(f"Run ID {record.get('run_id', 'N/A')}", style="dim")

    return Group(title, meta), color


# ------------------------------------------------------------
# Public report functions
# ------------------------------------------------------------

def display_experiment_artifacts(
    runs_dir,
    experiment_id,
    console=None,
    full=False,
    summary_only=False,
):
    console = console or Console()

    experiment_dir, experiment = find_experiment(runs_dir, experiment_id)
    manifest_path = experiment_dir / "experiment_manifest.json"
    try:
        manifest_path = manifest_path.resolve(strict=True)
        if (
            not manifest_path.is_relative_to(experiment_dir.resolve())
            or not manifest_path.is_file()
        ):
            manifest = {}
        else:
            manifest = load_json(manifest_path)
    except (OSError, RuntimeError, ValueError):
        manifest = {}

    provider = str(experiment.get("provider", "unknown")).lower()
    color = PROVIDER_COLORS.get(provider, DEFAULT_PROVIDER_COLOR)

    narrow = console.width < NARROW_WIDTH
    inner = console.width - 6  # outer border + padding

    tasks = experiment.get("tasks")
    if not isinstance(tasks, list):
        tasks = []

    experiment_type = experiment.get("experiment_type")
    if experiment_type not in {"single", "suite"}:
        experiment_type = "suite" if tasks else "single"

    display_name = (
        f"Suite · {len(tasks)} tasks"
        if experiment_type == "suite"
        else str(experiment.get("task_id", "Unknown task"))
    )

    title = Text()
    title.append(display_name, style="bold white")
    title.append("   ")
    title.append_text(build_badge(provider.upper(), color))
    title.append(f"  {experiment.get('model', 'Unknown model')}")

    meta = Text(
        f"Experiment {experiment_id}"
        f"   ·   status {manifest.get('status', 'Unknown')}",
        style="dim",
    )

    body_sections = [
        title,
        meta,
        Text(""),
        grid_row(
            console,
            section(
                "Experiment configuration",
                build_experiment_overview(experiment, manifest),
                color,
            ),
            section("Execution order", build_execution_order(experiment)),
            narrow,
            inner,
        ),
        section("Condition summary", build_condition_summary(experiment)),
        build_statistical_comparison_panel(experiment),
    ]

    if experiment_type == "suite":
        body_sections.append(
            section("Per-task summary", build_task_summary(experiment))
        )

    body_sections.append(
        section(
            "Artifact inventory",
            build_artifact_inventory(experiment_dir),
        )
    )

    body = Group(*body_sections)

    console.print(
        Panel(
            body,
            title="[bold cyan]SKILLTEST EXPERIMENT AUDIT[/bold cyan]",
            border_style=color,
            box=box.DOUBLE,
            padding=(1, 2),
        )
    )

    if summary_only:
        return experiment

    runs = experiment.get("runs", [])
    if not isinstance(runs, list):
        runs = []

    for run in runs:
        if not isinstance(run, dict):
            continue
        run_dir = experiment_dir / "runs" / str(run.get("run_id", ""))
        result_file = run.get("result_file") or run_dir / "result.json"
        try:
            runs_root = (experiment_dir / "runs").resolve(strict=True)
            result_path = Path(result_file).resolve(strict=True)
            if not result_path.is_relative_to(runs_root) or not result_path.is_file():
                raise ValueError
            record = load_json(result_path)
            run_dir = result_path.parent
        except (OSError, RuntimeError, TypeError, ValueError):
            record = {}

        if not record:
            console.print(
                Panel(
                    f"Could not load run {run.get('run_id')}",
                    title="[bold red]INDIVIDUAL RUN[/bold red]",
                    border_style="red",
                    box=box.DOUBLE,
                    padding=(1, 2),
                )
            )
            continue

        header, run_color = build_run_header(record, color)

        console.print(
            Panel(
                Group(
                    header,
                    Text(""),
                    build_run_body(
                        console, record, run_dir, full, narrow, inner,
                    ),
                ),
                title="[bold cyan]INDIVIDUAL RUN[/bold cyan]",
                border_style=run_color,
                box=box.DOUBLE,
                padding=(1, 2),
            )
        )

    return experiment


def display_run_artifacts(
    runs_dir,
    run_id,
    console=None,
    full=False,
):
    console = console or Console()

    run_dir, record = find_run(runs_dir, run_id)

    provider = str(record.get("provider", "unknown")).lower()
    color = PROVIDER_COLORS.get(provider, "white")

    narrow = console.width < NARROW_WIDTH
    inner = console.width - 6

    header, run_color = build_run_header(record, color)

    title = Text()
    title.append_text(build_badge(provider.upper(), color))
    title.append(f"  {record.get('model', 'Unknown model')}")

    console.print(
        Panel(
            Group(
                header,
                title,
                Text(""),
                build_run_body(
                    console, record, run_dir, full, narrow, inner,
                ),
            ),
            title="[bold cyan]SKILLTEST RUN AUDIT[/bold cyan]",
            border_style=run_color,
            box=box.DOUBLE,
            padding=(1, 2),
        )
    )

    return record