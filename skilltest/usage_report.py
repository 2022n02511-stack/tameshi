import json
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

from rich import box
from rich.align import Align
from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from skilltest.charts import (
    PROVIDER_COLORS,
    PROVIDER_PALETTES,
    DEFAULT_PROVIDER_PALETTE,
    format_tokens,
    render_bar,
    DEFAULT_PROVIDER_COLOR
)


NARROW_WIDTH = 100



# ------------------------------------------------------------------ data

def load_json(path):
    try:
        with Path(path).open(encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        return {}


def discover_runs(runs_dir, provider, model):
    """Load unique runs matching the exact provider and model."""

    runs = {}
    missing_metadata = 0

    for path in Path(runs_dir).rglob("result.json"):
        record = load_json(path)

        if not record:
            continue

        if record.get("provider") is None or record.get("model") is None:
            missing_metadata += 1
            continue

        if record["provider"] != provider or record["model"] != model:
            continue

        run_id = record.get("run_id")

        if not run_id:
            continue

        # Prevent duplicate counting of the same run.
        runs[run_id] = record

    return list(runs.values()), missing_metadata


def get_token_value(record, field):
    agent = record.get("agent_result") or {}
    value = agent.get(field)

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value

    return None


def get_daily_usage(records):
    daily = defaultdict(int)
    undated_runs = 0

    for record in records:
        started_at = record.get("started_at")

        if not started_at:
            undated_runs += 1
            continue

        try:
            timestamp = datetime.fromisoformat(
                started_at.replace("Z", "+00:00")
            )
            day = timestamp.date().isoformat()
        except (ValueError, TypeError, AttributeError):
            undated_runs += 1
            continue

        tokens = get_token_value(record, "total_tokens")

        if tokens is not None:
            daily[day] += tokens

    return dict(daily), undated_runs


def build_summary(records):
    total_runs = len(records)

    execution_successes = sum(
        record.get("agent_success") is True for record in records
    )

    evaluated_runs = [
        record for record in records
        if record.get("evaluation_passed") is not None
    ]

    evaluation_passes = sum(
        record.get("evaluation_passed") is True
        for record in evaluated_runs
    )

    end_to_end_successes = sum(
        record.get(
            "end_to_end_success",
            record.get("agent_success") is True
            and record.get("evaluation_passed") is True,
        ) is True
        for record in records
    )

    return {
        "total_runs": total_runs,
        "execution_successes": execution_successes,
        "evaluation_passes": evaluation_passes,
        "evaluated_runs": len(evaluated_runs),
        "end_to_end_successes": end_to_end_successes,
        "input_tokens": sum(
        values
        ) if (values := [
            get_token_value(r, "input_tokens") for r in records
            if get_token_value(r, "input_tokens") is not None
        ]) else None,

        "output_tokens": sum(
            values
        ) if (values := [
            get_token_value(r, "output_tokens") for r in records
            if get_token_value(r, "output_tokens") is not None
        ]) else None,

        "total_tokens": sum(
            values
        ) if (values := [
            get_token_value(r, "total_tokens") for r in records
            if get_token_value(r, "total_tokens") is not None
        ]) else None,
    }


# --------------------------------------------------------------- helpers

def ratio(successes, total):
    return successes / total if total else None


def rate(successes, total):
    value = ratio(successes, total)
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

def render_heatmap(daily_totals, provider, weeks=12):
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

        share = value / maximum

        if share <= 0.25:
            return palette[1]
        if share <= 0.50:
            return palette[2]
        if share <= 0.75:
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

    for weekday, name in enumerate(
        ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
    ):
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

def build_header(model, provider, provider_color, summary):
    title = Text()
    title.append(str(model), style="bold white")
    title.append("   ")
    title.append(f" {provider.upper()} ", style=f"bold black on {provider_color}")

    meta = Text(
        f"{summary['total_runs']} runs analysed",
        style="dim",
    )
    return Group(title, meta)


def build_kpi_cards(summary, provider_color):
    e2e = ratio(summary["end_to_end_successes"], summary["total_runs"])

    items = [
        ("Runs", str(summary["total_runs"]), "bold cyan", "bright_black"),
        (
            "End-to-end success",
            rate(summary["end_to_end_successes"], summary["total_runs"]),
            f"bold {rate_style(e2e)}",
            "bright_black",
        ),
        (
            "Total tokens",
            format_tokens(summary["total_tokens"]),
            "bold white",
            provider_color,
        ),
    ]

    cards = []
    for title, value, value_style, border in items:
        cards.append(
            Panel(
                Text(value, style=value_style, justify="center"),
                title=title,
                border_style=border,
                box=box.ROUNDED,
                padding=(0, 2),
                expand=True,
            )
        )
    return cards


def build_token_table(summary):
    table = Table(expand=True, box=box.SIMPLE_HEAD, padding=(0, 1))
    table.add_column("Token type", style="bold")
    table.add_column("Total", justify="right")

    table.add_row("Input", format_tokens(summary["input_tokens"]))
    table.add_row("Output", format_tokens(summary["output_tokens"]))
    table.add_row(
        "Total",
        Text(format_tokens(summary["total_tokens"]), style="bold"),
    )
    return table


def build_performance_table(summary):
    table = Table(expand=True, box=box.SIMPLE_HEAD, padding=(0, 1))
    table.add_column("Metric", style="bold")
    table.add_column("Result", justify="right")

    rows = (
        ("Agent execution",
         summary["execution_successes"], summary["total_runs"]),
        ("Evaluation pass rate",
         summary["evaluation_passes"], summary["evaluated_runs"]),
        ("End-to-end success",
         summary["end_to_end_successes"], summary["total_runs"]),
    )

    for label, successes, total in rows:
        table.add_row(
            label,
            Text(
                rate(successes, total),
                style=rate_style(ratio(successes, total)),
            ),
        )
    return table


def build_footer(undated_runs, missing_metadata):
    return Text(
        f"Runs without timestamps: {undated_runs}   ·   "
        f"Records missing provider/model metadata: {missing_metadata}",
        style="dim",
    )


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


def display_usage_report(
    runs_dir,
    provider,
    model,
    console=None,
):
    console = console or Console()

    records, missing_metadata = discover_runs(runs_dir, provider, model)

    if not records:
        console.print(
            Panel(
                f"No runs found for [bold]{provider}[/bold] "
                f"and [bold]{model}[/bold].",
                title="SKILLTEST USAGE REPORT",
                border_style="yellow",
            )
        )
        return None

    summary = build_summary(records)
    daily, undated_runs = get_daily_usage(records)

    color = PROVIDER_COLORS.get(provider, DEFAULT_PROVIDER_COLOR)

    narrow = console.width < NARROW_WIDTH
    inner = console.width - 6  # outer border + padding

    cards = build_kpi_cards(summary, color)
    if narrow:
        kpis = Group(*cards)
    else:
        kpis = Table.grid(expand=True, padding=(0, 1))
        for _ in cards:
            kpis.add_column(ratio=1)
        kpis.add_row(*cards)

    tokens = section("Token consumption", build_token_table(summary), color)
    performance = section(
        "Performance overview", build_performance_table(summary), color
    )
    activity = section(
        "Daily token activity · last 12 weeks",
        Align.center(render_heatmap(daily, provider)),
        color,
    )

    body = Group(
        build_header(model, provider, color, summary),
        Text(""),
        kpis,
        Text(""),
        grid_row(console, tokens, performance, narrow, inner),
        activity,
        Text(""),
        build_footer(undated_runs, missing_metadata),
    )

    console.print(
        Panel(
            body,
            title="[bold cyan]SKILLTEST MODEL USAGE REPORT[/bold cyan]",
            border_style=color,
            box=box.DOUBLE,
            padding=(1, 2),
        )
    )

    return summary
