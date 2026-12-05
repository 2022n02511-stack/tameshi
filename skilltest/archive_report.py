import json
from pathlib import Path

from rich import box
from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from skilltest.charts import PROVIDER_COLORS, format_tokens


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


def discover_archive(runs_dir, provider=None, model=None):
    root = Path(runs_dir)
    runs = {}
    experiments = []
    missing_provider = 0
    missing_model = 0

    experiments_dir = root / "experiments"

    # Discover experiment records and their nested runs.
    if experiments_dir.exists():
        for directory in sorted(experiments_dir.iterdir()):
            if not directory.is_dir():
                continue

            experiment = load_json(directory / "experiment.json")

            if not experiment:
                continue

            experiment_provider = experiment.get("provider")
            experiment_model = experiment.get("model")

            experiments.append({
                "id": experiment.get("experiment_id", directory.name),
                "task": experiment.get("task_id", "Unknown"),
                "provider": experiment_provider or "Unknown",
                "model": experiment_model or "Unknown",
                "repetitions": experiment.get("repetitions"),
                "run_count": len(experiment.get("runs", [])),
                "status": (
                    load_json(directory / "experiment_manifest.json").get(
                        "status", "Unknown"
                    )
                ),
            })

            for run in experiment.get("runs", []):
                run_id = run.get("run_id")
                result_path = Path(
                    run.get("result_file")
                    or directory / "runs" / str(run_id) / "result.json"
                )

                record = load_json(result_path)

                if not record:
                    continue

                agent = record.get("agent_result") or {}

                record_provider = (
                    record.get("provider") or experiment_provider
                )
                record_model = record.get("model") or experiment_model

                record = {
                    **record,
                    "provider": record_provider,
                    "model": record_model,
                    "condition": (
                        record.get("condition")
                        or run.get("condition")
                    ),
                    "_source": "experiment",
                    "_experiment_id": experiment.get("experiment_id"),
                    "_result_file": str(result_path),
                    "_input_tokens": agent.get("input_tokens"),
                    "_output_tokens": agent.get("output_tokens"),
                    "_total_tokens": agent.get("total_tokens"),
                }

                if run_id:
                    runs[run_id] = record

    # Discover standalone runs only at the root level.
    # Nested experiment runs are intentionally excluded here.
    if root.exists():
        for directory in sorted(root.iterdir()):
            if not directory.is_dir() or directory.name == "experiments":
                continue

            path = directory / "result.json"
            if not path.exists():
                continue

            record = load_json(path)
            run_id = record.get("run_id") or directory.name

            if run_id in runs:
                continue

            agent = record.get("agent_result") or {}

            record = {
                **record,
                "_source": "standalone",
                "_experiment_id": None,
                "_result_file": str(path),
                "_input_tokens": agent.get("input_tokens"),
                "_output_tokens": agent.get("output_tokens"),
                "_total_tokens": agent.get("total_tokens"),
            }

            runs[run_id] = record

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

    if provider:
        experiments = [
            item for item in experiments
            if item["provider"] == provider
        ]

    if model:
        experiments = [
            item for item in experiments
            if item["model"] == model
        ]

    return {
        "runs": filtered,
        "experiments": experiments,
        "missing_provider": missing_provider,
        "missing_model": missing_model,
        "total_discovered": len(runs),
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
        ]
        return sum(values) if values else None

    execution_successes = sum(
        record.get("agent_success") is True
        for record in records
    )

    evaluated = [
        record for record in records
        if record.get("evaluation_passed") is not None
    ]

    evaluation_passed = sum(
        record.get("evaluation_passed") is True
        for record in evaluated
    )

    end_to_end = sum(
        record.get("end_to_end_success") is True
        or (
            record.get("end_to_end_success") is None
            and record.get("agent_success") is True
            and record.get("evaluation_passed") is True
        )
        for record in records
    )

    durations = [
        (record.get("agent_result") or {}).get("duration_seconds")
        for record in records
    ]

    durations = [
        value for value in durations
        if isinstance(value, (int, float))
    ]

    return {
        "runs": len(records),
        "execution_successes": execution_successes,
        "evaluation_passed": evaluation_passed,
        "evaluated": len(evaluated),
        "end_to_end": end_to_end,
        "input_tokens": token_total("_input_tokens"),
        "output_tokens": token_total("_output_tokens"),
        "total_tokens": token_total("_total_tokens"),
        "average_duration": (
            sum(durations) / len(durations) if durations else None
        ),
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
    e2e_style = (
        f"bold {rate_style(summary['end_to_end'], summary['runs'])}"
        if summary["runs"] else "bold white"
    )

    items = [
        ("Recorded runs", str(summary["runs"]), "bold cyan", "bright_black"),
        ("Experiments", str(experiment_count), "bold white", "bright_black"),
        ("E2E successes", str(summary["end_to_end"]), e2e_style, "bright_black"),
        (
            "Total tokens",
            format_tokens(summary["total_tokens"]),
            "bold white",
            color,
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


def build_condition_summary(runs):
    table = make_table([
        ("Condition", {"style": "bold"}),
        ("Runs", {"justify": "right"}),
        ("Exec. success", {"justify": "right"}),
        ("Eval. passed", {"justify": "right"}),
        ("Tokens", {"justify": "right"}),
    ])

    for condition in CONDITIONS:
        items = [
            record for record in runs.values()
            if record.get("condition") == condition
        ]

        execution = sum(
            item.get("agent_success") is True for item in items
        )

        evaluated = [
            item for item in items
            if item.get("evaluation_passed") is not None
        ]

        passed = sum(
            item.get("evaluation_passed") is True
            for item in evaluated
        )

        tokens = sum(
            item["_total_tokens"]
            for item in items
            if isinstance(item.get("_total_tokens"), (int, float))
        )

        table.add_row(
            condition.capitalize(),
            str(len(items)),
            Text(
                f"{execution}/{len(items)}",
                style=rate_style(execution, len(items)),
            ),
            Text(
                f"{passed}/{len(evaluated)}",
                style=rate_style(passed, len(evaluated)),
            ),
            format_tokens(tokens),
        )

    return table


def build_experiment_table(experiments):
    table = make_table([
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
            "", "", "", "", "",
        )
        return table

    for item in experiments:
        table.add_row(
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
            "", "", "", "", "", "",
        )
        return table

    for run_id, record in sorted(runs.items(), key=lambda item: str(item[0])):
        e2e = record.get("end_to_end_success")

        if e2e is None:
            e2e = (
                record.get("agent_success") is True
                and record.get("evaluation_passed") is True
            )

        table.add_row(
            Text(str(run_id)[:12]),
            Text(str(record.get("_source", "Unknown"))),
            Text(str(record.get("task_id", "Unknown"))),
            Text(str(record.get("condition") or "Unknown")),
            Text(str(record.get("provider") or "Unknown")),
            Text(str(record.get("model") or "Unknown")),
            Text(
                "PASS" if e2e else "FAIL",
                style="bold green" if e2e else "bold red",
            ),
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


def build_coverage(archive, run_count):
    notes = []

    if archive["missing_provider"]:
        notes.append(
            f"{archive['missing_provider']} historical runs lack provider metadata."
        )

    if archive["missing_model"]:
        notes.append(
            f"{archive['missing_model']} historical runs lack model metadata."
        )

    if archive["total_discovered"] > run_count:
        notes.append(
            f"{archive['total_discovered'] - run_count} runs excluded by filters."
        )

    if notes:
        return Panel(
            Group(*(Text(note, style="yellow") for note in notes)),
            title="[bold]Data coverage[/bold]",
            title_align="left",
            border_style="yellow",
            box=box.ROUNDED,
            padding=(0, 1),
        )

    return Text(
        "No missing provider/model metadata detected.",
        style="dim",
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
    runs_dir="runs",
    provider=None,
    model=None,
    console=None,
):
    console = console or Console()

    archive = discover_archive(
        runs_dir,
        provider=provider,
        model=model,
    )

    runs = archive["runs"]
    experiments = archive["experiments"]
    summary = calculate_summary(runs)

    color = PROVIDER_COLORS.get(str(provider).lower(), "cyan") if provider else "cyan"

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
        grid_row(console, tokens, failures, narrow, inner),
        section("Condition breakdown", build_condition_summary(runs)),
        section("Experiment history", build_experiment_table(experiments)),
        section(
            "Standalone and experiment run history",
            build_run_table(runs),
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