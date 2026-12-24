import json
from datetime import date, datetime, timedelta
from pathlib import Path

from rich import box
from rich.align import Align
from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from skilltest.statistical_comparison import build_statistical_comparison
from skilltest.charts import (
    PROVIDER_COLORS,
    PROVIDER_PALETTES,
    DEFAULT_PROVIDER_PALETTE,
    format_tokens,
    render_bar,
    DEFAULT_PROVIDER_COLOR
)


CONDITIONS = ("baseline", "skill", "control")
NARROW_WIDTH = 100



# ------------------------------------------------------------------ data

def load_json(path):
    try:
        with Path(path).open(encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        return {}


def load_run_details(experiment):
    details = {}

    for run in experiment.get("runs", []):
        record = load_json(run.get("result_file", ""))
        agent = record.get("agent_result") or {}

        details[run.get("run_id")] = {
            "input_tokens": agent.get("input_tokens"),
            "output_tokens": agent.get("output_tokens"),
            "total_tokens": agent.get("total_tokens"),
            "duration": agent.get("duration_seconds"),
            "tool_calls": agent.get("tool_calls") or [],
            "failure_category": (
                record.get("failure_category")
                or agent.get("failure_category")
                or run.get("failure_category")
            ),
            "started_at": record.get("started_at"),
        }

    return details


def get_metrics(experiment, condition, details):
    summary = experiment.get("summary", {}).get(condition, {})

    runs = [
        run for run in experiment.get("runs", [])
        if run.get("condition") == condition
    ]

    total = summary.get("total_runs", len(runs))

    execution_successes = summary.get(
        "execution_successes",
        sum(bool(run.get("agent_success")) for run in runs),
    )

    evaluated = summary.get(
        "evaluated_runs",
        sum(run.get("evaluation_passed") is not None for run in runs),
    )

    evaluation_passed = summary.get(
        "evaluation_passed_runs",
        sum(run.get("evaluation_passed") is True for run in runs),
    )

    evaluation_failed = summary.get(
        "evaluation_failed_runs",
        max(0, evaluated - evaluation_passed),
    )

    passed = summary.get(
        "end_to_end_successes",
        summary.get(
            "passed_runs",
            sum(
                bool(run.get("agent_success"))
                and run.get("evaluation_passed") is True
                for run in runs
            ),
        ),
    )

    run_details = [details.get(run.get("run_id"), {}) for run in runs]

    def token_total(field):
        values = [
            item[field] for item in run_details
            if item.get(field) is not None
        ]
        if values:
            return sum(values)
        return summary.get(field)

    durations = [
        item["duration"] for item in run_details
        if isinstance(item.get("duration"), (int, float))
    ]

    tool_calls = sum(len(item.get("tool_calls", [])) for item in run_details)

    failure_categories = {}
    for item in run_details:
        category = item.get("failure_category")
        if category:
            failure_categories[category] = failure_categories.get(category, 0) + 1

    return {
        "runs": total,
        "execution_successes": execution_successes,
        "execution_failures": max(0, total - execution_successes),
        "evaluated": evaluated,
        "evaluation_passed": evaluation_passed,
        "evaluation_failed": evaluation_failed,
        "passed": passed,
        "failed": max(0, total - passed),
        "execution_rate": execution_successes / total if total else None,
        "evaluation_rate": evaluation_passed / evaluated if evaluated else None,
        "pass_rate": passed / total if total else None,
        "input_tokens": token_total("input_tokens"),
        "output_tokens": token_total("output_tokens"),
        "total_tokens": token_total("total_tokens"),
        "average_duration": sum(durations) / len(durations) if durations else None,
        "tool_calls": tool_calls,
        "failure_categories": failure_categories,
    }


def build_daily_usage(details):
    usage = {}

    for item in details.values():
        started_at = item.get("started_at")

        if not started_at:
            continue

        try:
            day = datetime.fromisoformat(
                started_at.replace("Z", "+00:00")
            ).date()
        except (ValueError, TypeError, AttributeError):
            continue

        total = item.get("total_tokens")

        # Recover total when the provider only supplies input/output.
        if total is None:
            total = (
                (item.get("input_tokens") or 0)
                + (item.get("output_tokens") or 0)
            )

        key = day.isoformat()
        usage[key] = usage.get(key, 0) + total

    return usage


# --------------------------------------------------------------- helpers

def rate(value):
    return f"{value:.1%}" if value is not None else "N/A"


def rate_style(value):
    if value is None:
        return "dim"
    if value >= 0.8:
        return "green"
    if value >= 0.5:
        return "yellow"
    return "red"


# --------------------------------------------------------------- heatmap

def render_github_heatmap(daily_totals, provider="groq", weeks=12):
    """GitHub-style heatmap. Returns a single renderable."""

    palette = PROVIDER_PALETTES.get(
        provider,
        DEFAULT_PROVIDER_PALETTE,
    )

    today = date.today()
    start = today - timedelta(days=today.weekday()) - timedelta(weeks=weeks - 1)
    maximum = max(daily_totals.values(), default=0)

    def shade(value):
        if value <= 0 or maximum <= 0:
            return palette[0]
        ratio = value / maximum
        if ratio <= 0.25:
            return palette[1]
        if ratio <= 0.50:
            return palette[2]
        if ratio <= 0.75:
            return palette[3]
        return palette[4]

    # Month labels: one 2-char column per week so labels line up with cells.
    slots = [" "] * (weeks * 2 + 4)
    last_label_end = -1
    for week in range(weeks):
        monday = start + timedelta(weeks=week)
        previous = start + timedelta(weeks=week - 1)
        if week == 0 or monday.month != previous.month:
            col = week * 2
            if col > last_label_end:
                for i, ch in enumerate(monday.strftime("%b")):
                    slots[col + i] = ch
                last_label_end = col + 3

    rows = [Text("    " + "".join(slots).rstrip(), style="dim")]

    for weekday, name in enumerate(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")):
        label = name if weekday % 2 == 0 else "   "
        line = Text(f"{label} ", style="dim")

        for week in range(weeks):
            day = start + timedelta(weeks=week, days=weekday)
            if day > today:
                line.append("  ")
            else:
                value = daily_totals.get(day.isoformat(), 0)
                line.append("■ ", style=shade(value))
        rows.append(line)

    legend = Text("    Less ", style="dim")
    for color in palette:
        legend.append("■ ", style=color)
    legend.append("More", style="dim")
    rows.append(legend)

    return Group(*rows)


# -------------------------------------------------------------- sections

def build_header(experiment, provider, provider_color):
    title = Text()
    title.append(str(experiment.get("task_id", "Unknown task")), style="bold white")
    title.append("   ")
    title.append(f" {provider.upper()} ", style=f"bold black on {provider_color}")
    title.append(f"  {experiment.get('model', 'Unknown model')}", style="white")

    meta = Text(
        f"ID {str(experiment.get('experiment_id', 'N/A'))[:16]}"
        f"   ·   {experiment.get('repetitions', 'N/A')} repetitions"
        f"   ·   seed {experiment.get('seed', 'N/A')}",
        style="dim",
    )
    return Group(title, meta)


def build_kpi_cards(metrics, provider_color):
    """One headline card per condition, with delta vs. baseline."""

    baseline_rate = metrics["baseline"]["pass_rate"]
    cards = []

    for condition, item in metrics.items():
        pass_rate = item["pass_rate"]

        body = Text(justify="center")
        body.append(f"{rate(pass_rate)}\n", style=f"bold {rate_style(pass_rate)}")
        body.append(f"{item['passed']}/{item['runs']} end-to-end\n", style="dim")

        if condition != "baseline" and None not in (pass_rate, baseline_rate):
            delta = (pass_rate - baseline_rate) * 100
            arrow = "▲" if delta > 0 else "▼" if delta < 0 else "■"
            style = "green" if delta > 0 else "red" if delta < 0 else "dim"
            body.append(f"{arrow} {delta:+.1f} pp vs baseline", style=style)
        else:
            body.append("reference" if condition == "baseline" else "n/a", style="dim")

        cards.append(
            Panel(
                body,
                title=condition.capitalize(),
                border_style=provider_color if condition == "skill" else "bright_black",
                box=box.ROUNDED,
                padding=(0, 2),
                expand=True,
            )
        )

    return cards


def build_performance_table(metrics):
    table = Table(expand=True, box=box.SIMPLE_HEAD, padding=(0, 1))
    table.add_column("Condition", style="bold")
    table.add_column("Runs", justify="right")
    table.add_column("Exec.", justify="right")
    table.add_column("Eval.", justify="right")
    table.add_column("E2E", justify="right")

    for condition, item in metrics.items():
        table.add_row(
            condition.capitalize(),
            str(item["runs"]),
            Text(rate(item["execution_rate"]), style=rate_style(item["execution_rate"])),
            f"{item['evaluation_passed']}/{item['evaluated']}" if item["evaluated"] else "N/A",
            Text(rate(item["pass_rate"]), style=f"bold {rate_style(item['pass_rate'])}"),
        )
    return table


def build_token_table(metrics, provider_color):
    maximum = max((m["total_tokens"] or 0 for m in metrics.values()), default=0)

    table = Table(expand=True, box=box.SIMPLE_HEAD, padding=(0, 1))
    table.add_column("Condition", style="bold")
    table.add_column("In", justify="right")
    table.add_column("Out", justify="right")
    table.add_column("Total", justify="right")
    table.add_column("", min_width=12)

    for condition, item in metrics.items():
        total = item["total_tokens"]
        bar = render_bar(total, maximum, width=12) if total is not None else "N/A"
        table.add_row(
            condition.capitalize(),
            format_tokens(item["input_tokens"]),
            format_tokens(item["output_tokens"]),
            format_tokens(total),
            Text(bar, style=provider_color),
        )
    return table


def build_execution_table(metrics):
    table = Table(expand=True, box=box.SIMPLE_HEAD, padding=(0, 1))
    table.add_column("Condition", style="bold")
    table.add_column("Exec. fail", justify="right")
    table.add_column("Eval. fail", justify="right")
    table.add_column("Avg time", justify="right")
    table.add_column("Tools", justify="right")

    for condition, item in metrics.items():
        duration = item["average_duration"]
        table.add_row(
            condition.capitalize(),
            Text(str(item["execution_failures"]),
                 style="red" if item["execution_failures"] else "dim"),
            Text(str(item["evaluation_failed"]),
                 style="red" if item["evaluation_failed"] else "dim"),
            f"{duration:.2f}s" if duration is not None else "N/A",
            str(item["tool_calls"]),
        )
    return table


def format_effect(value):
    if value is None:
        return "N/A"
    return f"{value:+.2f} pp"


def format_confidence_interval(result):
    lower = result.get("ci_lower_pp")
    upper = result.get("ci_upper_pp")

    if lower is None or upper is None:
        return "Unavailable"

    return f"[{lower:+.2f}, {upper:+.2f}]"


def build_statistical_comparison_table(comparison):
    table = Table(
        expand=True,
        box=box.SIMPLE_HEAD,
        padding=(0, 1),
    )

    table.add_column("Comparison", style="bold")
    table.add_column("Effect", justify="right")
    table.add_column("95% CI", justify="right")
    table.add_column("Verdict", justify="center")
    table.add_column("Tasks", justify="right")
    table.add_column("Matched", justify="right")
    table.add_column("Excluded", justify="right")

    comparisons = comparison.get("comparisons", {})

    labels = (
        ("skill_vs_control", "Skill vs Control"),
        ("skill_vs_baseline", "Skill vs Baseline"),
    )

    for key, label in labels:
        result = comparisons.get(key)

        if not isinstance(result, dict):
            continue

        verdict = result.get("verdict", "inconclusive")
        verdict_style = {
            "helped": "bold green",
            "hurt": "bold red",
            "inconclusive": "yellow",
        }.get(verdict, "dim")

        table.add_row(
            label,
            format_effect(result.get("effect_pp")),
            format_confidence_interval(result),
            Text(verdict.capitalize(), style=verdict_style),
            str(result.get("contributing_tasks", 0)),
            str(result.get("matched_pairs", 0)),
            str(result.get("excluded_pairs", 0)),
        )

    return table


def build_statistical_comparison_section(comparison):
    if not isinstance(comparison, dict):
        return section(
            "Statistical comparison",
            Text("Statistical comparison unavailable.", style="dim"),
            "cyan",
        )

    if comparison.get("status") != "available":
        reason = comparison.get(
            "unavailable_reason",
            "Insufficient experiment metadata.",
        )

        return section(
            "Statistical comparison",
            Text(f"Unavailable: {reason}", style="yellow"),
            "cyan",
        )

    parts = [
        Text(
            "Primary: Skill vs Control  ·  Secondary: Skill vs Baseline",
            style="dim",
        ),
        Text(""),
        build_statistical_comparison_table(comparison),
    ]

    comparisons = comparison.get("comparisons", {})

    for key, label in (
        ("skill_vs_control", "Skill vs Control"),
        ("skill_vs_baseline", "Skill vs Baseline"),
    ):
        result = comparisons.get(key)

        if not isinstance(result, dict):
            continue

        coverage = result.get("pair_coverage")
        if coverage is not None:
            parts.append(
                Text(
                    f"{label} coverage: {coverage:.1%} "
                    f"({result.get('matched_pairs', 0)} matched / "
                    f"{result.get('scheduled_pairs', 0)} scheduled)",
                    style="dim",
                )
            )

        exclusions = result.get("exclusions_by_reason", {})
        if exclusions:
            details = ", ".join(
                f"{reason}: {count}"
                for reason, count in sorted(exclusions.items())
            )
            parts.append(
                Text(f"{label} exclusions: {details}", style="dim")
            )

        if result.get("inference_status") == "insufficient_tasks":
            parts.append(
                Text(
                    f"{label}: inferential CI unavailable; "
                    f"fewer than 10 contributing tasks.",
                    style="yellow",
                )
            )

            per_task = result.get("per_task", [])

            if per_task:
                task_table = Table(
                    expand=True,
                    box=box.SIMPLE_HEAD,
                    padding=(0, 1),
                )
                task_table.add_column("Task")
                task_table.add_column("Effect", justify="right")
                task_table.add_column("Matched", justify="right")

                for item in per_task:
                    task_table.add_row(
                        str(item["task_id"]),
                        format_effect(item["effect_pp"]),
                        str(item["matched_pairs"]),
                    )

                parts.append(task_table)

    parts.append(
        Text(
            "Effect is the equal-task-weighted difference in "
            "end-to-end success rates.",
            style="dim italic",
        )
    )

    return section(
        "Statistical comparison",
        Group(*parts),
        "cyan",
    )


def build_footer(metrics):
    parts = []

    failures = {}
    for item in metrics.values():
        for category, count in item["failure_categories"].items():
            failures[category] = failures.get(category, 0) + count

    if failures:
        line = Text("Failures  ", style="bold red")
        for category, count in sorted(failures.items()):
            line.append(f"{category} ", style="red")
            line.append(f"{count}   ", style="bold")
        parts.append(line)

    available = [
        (c, m["pass_rate"]) for c, m in metrics.items()
        if m["pass_rate"] is not None
    ]
    result = Text("Result    ", style="bold cyan")
    if available:
        best, best_rate = max(available, key=lambda x: x[1])
        result.append(
            f"{best.capitalize()} had the highest observed "
            f"end-to-end success rate ({best_rate:.1%}).",
            style="bold green",
        )
    else:
        result.append("No pass-rate data available.", style="dim")
    parts.append(result)

    parts.append(
        Text(
            "Descriptive only: small samples do not establish statistical significance.",
            style="dim italic",
        )
    )
    return Group(*parts)


# ---------------------------------------------------------------- layout

def section(title, body, color):
    return Panel(
        body,
        title=f"[bold]{title}[/bold]",
        title_align="left",
        border_style=color,
        box=box.ROUNDED,
        padding=(0, 1),
    )


def equalize_heights(console, panels, width):
    """Make panels in one row the same height so borders line up."""
    options = console.options.update_width(max(width, 10))
    height = max(len(console.render_lines(p, options, pad=False)) for p in panels)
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


def display_experiment_report(experiment_file, console=None):
    console = console or Console()
    experiment = load_json(experiment_file)

    if not experiment:
        raise ValueError(f"Could not read experiment: {experiment_file}")

    provider = experiment.get("provider", "unknown").lower()
    color = PROVIDER_COLORS.get(provider, DEFAULT_PROVIDER_COLOR)

    details = load_run_details(experiment)
    metrics = {c: get_metrics(experiment, c, details) for c in CONDITIONS}
    
    statistical_comparison = build_statistical_comparison(experiment)
    statistical_section = build_statistical_comparison_section(
        statistical_comparison
    )

    narrow = console.width < NARROW_WIDTH
    inner = console.width - 6  # outer border + padding

    cards = build_kpi_cards(metrics, color)
    if narrow:
        kpis = Group(*cards)
    else:
        kpis = Table.grid(expand=True, padding=(0, 1))
        for _ in cards:
            kpis.add_column(ratio=1)
        kpis.add_row(*cards)

    performance = section("Performance", build_performance_table(metrics), "cyan")
    tokens = section("Token usage", build_token_table(metrics, color), color)
    activity = section(
        "Token activity · last 12 weeks",
        Align.center(render_github_heatmap(build_daily_usage(details), provider, 12)),
        color,
    )
    execution = section("Execution details", build_execution_table(metrics), "cyan")

    body = Group(
        build_header(experiment, provider, color),
        Text(""),
        kpis,
        Text(""),
        statistical_section,
        Text(""),
        grid_row(console, performance, tokens, narrow, inner),
        grid_row(console, activity, execution, narrow, inner),
        Text(""),
        build_footer(metrics),
    )

    console.print(
        Panel(
            body,
            title="[bold cyan]SKILLTEST REPORT[/bold cyan]",
            border_style=color,
            box=box.DOUBLE,
            padding=(1, 2),
        )
    )

    return metrics