import threading
from time import monotonic

from rich import box
from rich.console import Console, Group
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text


BLUE = "#4C8DFF"
BLUE_DEEP = "#1F4FBF"
STEEL = "#E6EDF7"
MUTED = "#7F8AA3"

MAX_WIDTH = 110
WIDE = 100          # shows provider · model and task columns
MEDIUM = 76         # shows provider · model only
PANEL_CHROME = 6    # panel border + padding
CHROME_ROWS = 12    # fixed lines around the agent table

STATUS_RANK = {"running": 0, "failed": 1, "queued": 2, "completed": 3}


# ------------------------------------------------------------
# Helpers
# ------------------------------------------------------------

def fmt_elapsed(seconds):
    if seconds is None:
        return "-"
    if seconds < 60:
        return f"{seconds:.1f}s"
    seconds = int(seconds)
    return f"{seconds // 60}:{seconds % 60:02d}"


def bar(done, total, width):
    filled = round(width * done / total) if total else 0
    text = Text()
    text.append("█" * filled, style=BLUE)
    text.append("░" * (width - filled), style=BLUE_DEEP)
    return text


def outcome_of(agent):
    """Return benchmark outcome independently of execution status."""
    if agent.status == "queued":
        return "WAITING", MUTED

    if agent.status == "running":
        return "IN PROGRESS", BLUE

    if agent.status == "failed":
        return "ORCH ERROR", "red"

    result = agent.result

    if result is None:
        return "NO RESULT", STEEL

    if not result.agent_success:
        return "AGENT FAIL", "red"

    if result.evaluation_skipped:
        return "SKIPPED", STEEL

    if result.evaluation_passed:
        return "PASSED", "green"

    return "TEST FAIL", "yellow"


def agent_bar(agent, width, now, phase):
    """Queued: empty track. Running: moving sweep. Finished: solid bar."""
    label, color = outcome_of(agent)
    text = Text()

    if agent.status == "queued":
        text.append("░" * width, style=BLUE_DEEP)

    elif agent.status == "running":
        segment = 5
        head = (int(now * 10) + phase * 3) % (width + segment)
        for index in range(width):
            lit = head - segment < index <= head
            text.append(
                "█" if lit else "░",
                style=BLUE if lit else BLUE_DEEP,
            )

    else:
        text.append("█" * width, style=color)

    return text


def count_line(running, queued, completed, failed):
    line = Text()
    items = (
        ("running", running, BLUE),
        ("queued", queued, MUTED),
        ("completed", completed, "green"),
        ("failed", failed, "red"),
    )

    for index, (label, value, color) in enumerate(items):
        if index:
            line.append("   ")
        line.append("■ ", style=f"bold {color}" if value else MUTED)
        line.append(f"{label} ", style=MUTED)
        line.append(str(value), style=f"bold {color}" if value else MUTED)

    return line


# ------------------------------------------------------------
# Dashboard
# ------------------------------------------------------------

class AgentDashboard:
    def __init__(self, console=None):
        self.console = console or Console()
        self._result = None
        self._lock = threading.Lock()
        self._live = None

    def __enter__(self):
        self._live = Live(
            self,
            console=self.console,
            refresh_per_second=8,
            transient=False,
        )
        self._live.start()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if self._live is not None:
            self._live.refresh()
            self._live.stop()

    def __call__(self, result):
        with self._lock:
            self._result = result

        if self._live is not None:
            self._live.refresh()

    def __rich_console__(self, console, options):
        with self._lock:
            result = self._result

        width = min(options.max_width, MAX_WIDTH)

        if result is None:
            yield Panel(
                Text("Preparing agents...", style=MUTED),
                title=Text("TAMESHI", style=f"bold {BLUE}"),
                title_align="left",
                border_style=BLUE,
                box=box.ROUNDED,
                padding=(0, 2),
                width=width,
            )
            return

        agents = list(result.agents)
        now = monotonic()

        completed = sum(a.status == "completed" for a in agents)
        failed = sum(a.status == "failed" for a in agents)
        running = sum(a.status == "running" for a in agents)
        queued = sum(a.status == "queued" for a in agents)

        total = len(agents)
        finished = completed + failed
        all_done = total > 0 and finished == total

        # ---- elapsed for the whole run ----
        starts = [a.started_at for a in agents if a.started_at is not None]
        if starts:
            ends = [a.finished_at for a in agents if a.finished_at is not None]
            end = max(ends) if all_done and ends else now
            elapsed = end - min(starts)
        else:
            elapsed = None

        # ---- header ----
        title = Text()
        title.append("TAMESHI", style=f"bold {BLUE}")
        title.append("  multi-agent orchestration", style=MUTED)

        meta = Text(
            f"mode {result.mode}  ·  {total} agents",
            style=MUTED,
            no_wrap=True,
            overflow="ellipsis",
        )

        # ---- overall bar ----
        if not all_done:
            label, color = "RUNNING", BLUE
        elif failed:
            label, color = "DONE", "yellow"
        else:
            label, color = "DONE", "green"

        inner = width - PANEL_CHROME
        bar_width = max(10, min(40, inner - 28))

        overall = Text()
        overall.append(f"{label:<9}", style=f"bold {color}")
        overall.append_text(bar(finished, total, bar_width))
        overall.append(f"  {finished}/{total}  ", style=STEEL)
        overall.append(fmt_elapsed(elapsed), style=STEEL)

        counts = count_line(running, queued, completed, failed)

        # ---- errors (kept as a short footer, not extra table rows) ----
        errors = [a for a in agents if a.error][-3:]
        error_lines = []
        limit = max(20, inner - 14)

        for agent in errors:
            message = " ".join(str(agent.error).split())
            if len(message) > limit:
                message = message[: limit - 1] + "…"
            line = Text(no_wrap=True, overflow="ellipsis")
            line.append(f"{agent.agent_id[:10]:<10} ", style="red")
            line.append(message, style=MUTED)
            error_lines.append(line)

        # ---- choose rows that fit in one window ----
        overhead = CHROME_ROWS + (len(error_lines) + 1 if error_lines else 0)
        max_rows = max(4, console.height - overhead)

        indexed = list(enumerate(agents))
        hidden = 0

        if len(indexed) > max_rows:
            keep = sorted(
                indexed,
                key=lambda pair: (STATUS_RANK.get(pair[1].status, 4), pair[0]),
            )[: max_rows - 1]
            keep.sort(key=lambda pair: pair[0])
            hidden = len(indexed) - len(keep)
            indexed = keep

        # ---- responsive columns ----
        show_model = inner >= MEDIUM
        show_task = inner >= WIDE - PANEL_CHROME

        id_w = min(14, max((len(a.agent_id) for a in agents), default=5))
        status_w = 10
        outcome_w = 11
        elapsed_w = 7
        model_w = 26 if show_task else 22
        task_w = 16

        columns = 3 + (1 if show_model else 0) + (1 if show_task else 0)
        fixed = 2 + id_w + status_w + outcome_w + elapsed_w
        if show_model:
            fixed += model_w
        if show_task:
            fixed += task_w
        fixed += 2 * (columns + 1)  # column padding

        track_w = max(8, min(30, inner - fixed))

        table = Table(
            box=box.SIMPLE_HEAD,
            expand=False,
            show_edge=False,
            padding=(0, 1),
            pad_edge=False,
        )
        table.add_column("", width=1, no_wrap=True)
        table.add_column("AGENT", width=id_w, no_wrap=True, overflow="ellipsis")
        if show_model:
            table.add_column(
                "PROVIDER · MODEL", width=model_w,
                no_wrap=True, overflow="ellipsis",
            )
        if show_task:
            table.add_column(
                "TASK", width=task_w, no_wrap=True, overflow="ellipsis",
            )
        table.add_column("PROGRESS", width=track_w, no_wrap=True)
        table.add_column("STATUS", width=status_w, no_wrap=True)
        table.add_column("OUTCOME", width=outcome_w, no_wrap=True)
        table.add_column(
            "TIME", width=elapsed_w, justify="right", no_wrap=True,
        )

        marker_of = {
            "queued": ("○", MUTED),
            "running": ("●", BLUE),
            "completed": ("✓", "green"),
            "failed": ("✗", "red"),
        }

        for index, agent in indexed:
            label_text, color = outcome_of(agent)
            glyph, glyph_color = marker_of.get(agent.status, ("·", MUTED))

            if agent.started_at is None:
                seconds = None
            else:
                end = (
                    agent.finished_at
                    if agent.finished_at is not None
                    else now
                )
                seconds = end - agent.started_at

            cells = [
                Text(glyph, style=f"bold {glyph_color}"),
                Text(str(agent.agent_id), style="bold"),
            ]

            if show_model:
                cells.append(
                    Text(
                        f"{agent.config.provider} · {agent.config.model}",
                        style=MUTED,
                    )
                )

            if show_task:
                cells.append(Text(str(agent.config.task.id), style=MUTED))

            cells.append(agent_bar(agent, track_w, now, index))

            status_color = {
                "queued": MUTED,
                "running": BLUE,
                "completed": "green",
                "failed": "red",
            }.get(agent.status, STEEL)

            cells.append(
                Text(agent.status.upper(), style=f"bold {status_color}")
            )
            cells.append(Text(label_text, style=f"bold {color}"))
            cells.append(Text(fmt_elapsed(seconds), style=STEEL))

            table.add_row(*cells)

        parts = [title, meta, Text(""), overall, counts, Text(""), table]

        if hidden:
            parts.append(
                Text(
                    f"+ {hidden} more agents not shown "
                    f"(running and failed are listed first)",
                    style=MUTED,
                )
            )

        if error_lines:
            parts.append(Text(""))
            parts.extend(error_lines)

        yield Panel(
            Group(*parts),
            border_style=BLUE,
            box=box.ROUNDED,
            padding=(0, 2),
            width=width,
        )