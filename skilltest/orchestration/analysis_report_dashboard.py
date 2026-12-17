from rich import box
from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from skilltest.charts import format_tokens, render_bar


BLUE = "#4C8DFF"
NARROW_WIDTH = 100

STATUS_COLORS = {
    "completed": "green",
    "partial": "yellow",
    "failed": "red",
}


# ------------------------------------------------------------
# Helpers
# ------------------------------------------------------------

def rate_style(value):
    """value is a 0-1 ratio, or None."""
    if value is None:
        return "dim"
    if value >= 0.8:
        return "green"
    if value >= 0.5:
        return "yellow"
    return "red"


def fmt_int(value):
    if value is None:
        return "—"
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return str(value)


def fmt_duration(value):
    if value is None:
        return "—"
    try:
        return f"{float(value):.2f}s"
    except (TypeError, ValueError):
        return "—"


def build_badge(label, color):
    return Text(f" {label} ", style=f"bold black on {color}")


def make_table(columns):
    table = Table(expand=True, box=box.SIMPLE_HEAD, padding=(0, 1))
    for name, options in columns:
        table.add_column(name, **options)
    return table


def section(title, content, color=BLUE):
    return Panel(
        content,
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


# ------------------------------------------------------------
# Sections
# ------------------------------------------------------------

def build_header(report, status, status_color):
    title = Text()
    title.append_text(build_badge(str(status).upper(), status_color))
    title.append("   analysis run", style="bold white")

    meta = Text(
        f"ID {report.get('run_id', 'N/A')}"
        f"   ·   started {report.get('started_at') or '—'}"
        f"   ·   generated {report.get('generated_at') or '—'}",
        style="dim",
        overflow="fold",
    )

    return Group(title, meta)


def build_kpi_cards(total, success_ratio, success_pct, duration, total_tokens):
    items = [
        ("Agents", str(total), "bold cyan", "bright_black"),
        (
            "Execution success rate",
            f"{success_pct:.1f}%",
            f"bold {rate_style(success_ratio)}",
            "bright_black",
        ),
        ("Duration", fmt_duration(duration), "bold white", "bright_black"),
        (
            "Total tokens",
            format_tokens(total_tokens) if total_tokens is not None else "—",
            "bold white",
            BLUE,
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


def build_summary_table(total, completed, failed, success_pct, duration):
    table = make_table([
        ("Metric", {"style": "bold", "no_wrap": True}),
        ("Value", {"justify": "right"}),
    ])

    table.add_row("Total agents", str(total))
    table.add_row("Completed", Text(str(completed), style="bold green"))
    table.add_row(
        "Failed",
        Text(str(failed), style="bold red" if failed else "dim"),
    )
    table.add_row("Execution success rate", f"{success_pct:.1f}%")
    table.add_row("Total duration", fmt_duration(duration))

    return table


def build_token_table(input_tokens, output_tokens, total_tokens):
    table = make_table([
        ("Token type", {"style": "bold", "no_wrap": True}),
        ("Total", {"justify": "right"}),
        ("", {"min_width": 12}),
    ])

    values = (
        ("Input", input_tokens, ""),
        ("Output", output_tokens, ""),
        ("Total", total_tokens, "bold"),
    )

    maximum = max(
        (value for _, value, _ in values if value is not None),
        default=0,
    )

    for label, value, style in values:
        table.add_row(
            label,
            Text(fmt_int(value), style=style),
            Text(render_bar(value or 0, maximum, width=12), style=BLUE),
        )

    return table


def build_agent_table(agents):
    table = make_table([
        ("", {"width": 1, "no_wrap": True}),
        ("Agent", {"style": "bold", "overflow": "fold"}),
        ("Provider", {}),
        ("Model", {"overflow": "fold"}),
        ("Status", {"no_wrap": True}),
        ("Duration", {"justify": "right", "no_wrap": True}),
        ("Tokens", {"justify": "right", "no_wrap": True}),
    ])

    if not agents:
        table.add_row(
            "", Text("No agents recorded", style="dim"),
            "", "", "", "", "",
        )
        return table

    marks = {
        "completed": ("✓", "green"),
        "failed": ("✗", "red"),
    }

    for agent in agents:
        agent_status = str(agent.get("status", "unknown"))
        glyph, color = marks.get(agent_status, ("●", "yellow"))

        table.add_row(
            Text(glyph, style=f"bold {color}"),
            Text(str(agent.get("agent_id", ""))),
            Text(str(agent.get("provider", ""))),
            Text(str(agent.get("model", ""))),
            Text(agent_status.upper(), style=f"bold {color}"),
            Text(fmt_duration(agent.get("duration_seconds"))),
            Text(fmt_int(agent.get("total_tokens"))),
        )

    return table


def build_failures(agents):
    panels = []

    for agent in agents:
        error = agent.get("error")

        if not error:
            continue

        panels.append(
            Panel(
                Text(str(error), style="red", overflow="fold"),
                title=f"[bold]{agent.get('agent_id', 'Agent')} — Failure[/bold]",
                title_align="left",
                border_style="red",
                box=box.ROUNDED,
                padding=(0, 1),
            )
        )

    return panels


# ------------------------------------------------------------
# Report
# ------------------------------------------------------------

def display_analysis_report(report, console=None):
    console = console or Console()

    agents = report.get("agents") or []
    total = report.get("total_agents", len(agents)) or 0
    completed = report.get("completed", 0) or 0
    failed = report.get("failed", 0) or 0
    success_rate = report.get("success_rate")

    if success_rate is None:
        success_rate = completed / total * 100 if total else 0.0

    success_pct = float(success_rate)
    success_ratio = success_pct / 100 if total else None

    duration = report.get("total_duration_seconds")
    status = str(report.get("status", "unknown"))
    status_color = STATUS_COLORS.get(status, "white")

    # Do not display unavailable token usage as zero.
    def token_total(field):
        known = [
            agent.get(field) for agent in agents
            if agent.get(field) is not None
        ]
        return sum(known) if known else None

    input_tokens = token_total("input_tokens")
    output_tokens = token_total("output_tokens")
    total_tokens = token_total("total_tokens")

    narrow = console.width < NARROW_WIDTH
    inner = console.width - 6  # outer border + padding

    cards = build_kpi_cards(
        total, success_ratio, success_pct, duration, total_tokens,
    )

    if narrow:
        kpis = Group(*cards)
    else:
        kpis = Table.grid(expand=True, padding=(0, 1))
        for _ in cards:
            kpis.add_column(ratio=1)
        kpis.add_row(*cards)

    summary_panel = section(
        "Summary",
        build_summary_table(total, completed, failed, success_pct, duration),
    )
    tokens_panel = section(
        "Token usage",
        build_token_table(input_tokens, output_tokens, total_tokens),
    )

    body = [
        build_header(report, status, status_color),
        Text(""),
        kpis,
        Text(""),
        grid_row(console, summary_panel, tokens_panel, narrow, inner),
        section("Agent results", build_agent_table(agents)),
    ]

    failures = build_failures(agents)

    if failures:
        body.append(Text(""))
        body.extend(failures)

    console.print(
        Panel(
            Group(*body),
            title="[bold cyan]TAMESHI ANALYSIS REPORT[/bold cyan]",
            border_style=BLUE,
            box=box.DOUBLE,
            padding=(1, 2),
        )
    )

    return report