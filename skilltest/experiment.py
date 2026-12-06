import hashlib
import json
import math
import random
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from time import monotonic

from rich import box
from rich.console import Console, Group
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from skilltest.paths import get_default_runs_dir
from skilltest.runner import run_task
from skilltest.task_loader import BenchmarkTask

CONDITIONS = ("baseline", "skill", "control")

BLUE = "#4C8DFF"
BLUE_DEEP = "#1F4FBF"
STEEL = "#E6EDF7"
MUTED = "#7F8AA3"

STATUS_STYLES = {
    "running": BLUE,
    "passed": "green",
    "completed": STEEL,
    "test_failed": "yellow",
    "failed": "red",
}

LEFT_W = 54
RIGHT_W = 58
GAP = 2
OUTER_CHROME = 6          # outer border + padding
SIDE_WIDTH = LEFT_W + GAP + RIGHT_W + OUTER_CHROME
STACKED_WIDTH = 96


# ------------------------------------------------------------
# Dashboard helpers
# ------------------------------------------------------------

def fmt_tokens(value):
    if value is None:
        return "N/A"
    value = int(value)
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if value >= 1_000:
        return f"{value / 1_000:.1f}K"
    return str(value)


def fmt_time(seconds):
    seconds = int(seconds)
    return f"{seconds // 60}:{seconds % 60:02d}"


def pct(value):
    return f"{value:.1%}" if value is not None else "N/A"


def rate_style(value):
    if value is None:
        return "dim"
    if value >= 0.8:
        return "green"
    if value >= 0.5:
        return "yellow"
    return "red"


def bar(done, total, width=30):
    filled = round(width * done / total) if total else 0
    text = Text()
    text.append("█" * filled, style=BLUE)
    text.append("░" * (width - filled), style=BLUE_DEEP)
    return text


def build_lane_track(history, statuses, slots, max_track):
    """One block per experiment this worker has run, coloured by outcome."""
    track = Text()
    slots = max(slots, len(history))

    if slots > max_track:
        track.append("… ", style=MUTED)
        history = history[-(max_track - 1):]
        slots = max_track - 1

    for index in range(slots):
        if index < len(history):
            style = STATUS_STYLES.get(statuses.get(history[index]), MUTED)
            track.append("■ ", style=f"bold {style}")
        else:
            track.append("· ", style=MUTED)

    return track


def build_summary_box(summary, expected, width):
    """Full per-condition summary: every figure from the old printout."""
    table = Table(box=box.SIMPLE_HEAD, expand=True, padding=(0, 1))
    table.add_column("Metric", style="bold", no_wrap=True)
    for condition in CONDITIONS:
        table.add_column(condition.capitalize(), justify="right", no_wrap=True)

    def row(label, getter, style_of=None):
        cells = []
        for condition in CONDITIONS:
            metrics = summary[condition]
            value = getter(metrics)
            style = style_of(metrics) if style_of else ""
            cells.append(Text(str(value), style=style))
        table.add_row(label, *cells)

    row("Total runs", lambda m: f"{m['total_runs']}/{expected}")
    row("Exec successes", lambda m: m["execution_successes"])
    row(
        "Exec failures",
        lambda m: m["execution_failures"],
        lambda m: "red" if m["execution_failures"] else "dim",
    )
    row("Evaluated runs", lambda m: m["evaluated_runs"])
    row("Eval passed", lambda m: m["evaluation_passed_runs"])
    row(
        "Eval failed",
        lambda m: m["evaluation_failed_runs"],
        lambda m: "yellow" if m["evaluation_failed_runs"] else "dim",
    )
    row(
        "Exec success rate",
        lambda m: pct(m["execution_success_rate"]),
        lambda m: rate_style(m["execution_success_rate"]),
    )
    row(
        "Coding pass rate",
        lambda m: pct(m["evaluation_pass_rate"]),
        lambda m: rate_style(m["evaluation_pass_rate"]),
    )
    row(
        "End-to-end rate",
        lambda m: pct(m["end_to_end_success_rate"]),
        lambda m: f"bold {rate_style(m['end_to_end_success_rate'])}",
    )
    row("Total tokens", lambda m: fmt_tokens(m["total_tokens"]))

    parts = [table]

    failure_lines = []
    for condition in CONDITIONS:
        categories = summary[condition]["failure_categories"]
        if categories:
            line = Text()
            line.append(f"{condition:<9}", style="bold red")
            line.append(
                "  ".join(f"{k} {v}" for k, v in sorted(categories.items())),
                style="red",
            )
            failure_lines.append(line)

    if failure_lines:
        parts.append(Text("Failure categories", style=f"bold {MUTED}"))
        parts.extend(failure_lines)
    else:
        parts.append(Text("No failure categories recorded.", style="dim"))

    return Panel(
        Group(*parts),
        title=Text("SUMMARY", style=f"bold {BLUE}"),
        title_align="left",
        border_style=BLUE_DEEP,
        box=box.ROUNDED,
        padding=(0, 1),
        width=width,
    )


def build_experiment_dashboard(ui):
    with ui["lock"]:
        jobs = ui["jobs"]
        statuses = dict(ui["statuses"])
        errors = dict(ui["errors"])
        started = dict(ui["started"])
        lanes = [list(lane) for lane in ui["lanes"]]
        results = list(ui["results_by_job"].values())

    console_width = ui["console"].width
    side = console_width >= SIDE_WIDTH
    left_w = LEFT_W if side else min(console_width, STACKED_WIDTH) - OUTER_CHROME
    bar_w = 28 if side else 30
    max_track = 10 if side else 40

    now = monotonic()
    finished = ui["finished"]
    end = ui["ended_at"] if ui["ended_at"] is not None else now
    elapsed = end - ui["started_at"]

    total = len(jobs)
    done = sum(
        1 for key in statuses
        if statuses[key] in ("passed", "test_failed", "failed", "completed")
    )

    # ---- header ----
    title = Text()
    title.append("TAMESHI", style=f"bold {BLUE}")
    title.append("  live experiment", style=MUTED)

    meta = Text(
        f"{ui['task_id']}  ·  {ui['provider']}  ·  {ui['model']}",
        style=MUTED,
        overflow="ellipsis",
        no_wrap=True,
    )

    # ---- overall bar ----
    state_label = {
        None: ("RUNNING", BLUE),
        "completed": ("DONE", "green"),
        "failed": ("FAILED", "red"),
    }[finished]

    overall = Text()
    overall.append(f"{state_label[0]:<8}", style=f"bold {state_label[1]}")
    overall.append_text(bar(done, total, bar_w))
    overall.append(f"  {done}/{total}  {fmt_time(elapsed)}", style=STEEL)

    # ---- worker lanes ----
    parallel = ui["parallel"]
    slots = math.ceil(total / parallel) if parallel else total

    lane_table = Table.grid(padding=(0, 2))
    lane_table.add_column(no_wrap=True)
    lane_table.add_column(no_wrap=True)
    lane_table.add_column(no_wrap=True)

    for index in range(parallel):
        history = lanes[index] if index < len(lanes) else []
        running = next(
            (key for key in reversed(history)
             if statuses.get(key) == "running"),
            None,
        )

        if running is not None:
            repetition, condition = running
            seconds = now - started.get(running, now)
            current = Text()
            current.append("● ", style=f"bold {BLUE}")
            current.append(f"{condition:<8}", style="bold")
            current.append(
                f" #{repetition} {fmt_time(seconds)}", style=MUTED,
            )
        else:
            current = Text("done" if finished else "idle", style=MUTED)

        lane_table.add_row(
            Text(f"W{index + 1}", style=f"bold {BLUE}"),
            build_lane_track(history, statuses, slots, max_track),
            current,
        )

    left_parts = [title, meta, Text(""), overall, Text(""), lane_table]

    # ---- recent errors ----
    if errors:
        left_parts.append(Text(""))
        limit = max(20, left_w - 16)
        for (repetition, condition), message in list(errors.items())[-3:]:
            style = (
                "yellow"
                if statuses.get((repetition, condition)) == "test_failed"
                else "red"
            )
            text = " ".join(str(message).split())
            if len(text) > limit:
                text = text[:limit - 1] + "…"
            line = Text()
            line.append(f"#{repetition} {condition:<8}", style=style)
            line.append(text, style=MUTED)
            left_parts.append(line)

    left = Group(*left_parts)

    # ---- summary (right side, or below when the terminal is narrow) ----
    summary = summarize_results(results)
    summary_box = build_summary_box(
        summary,
        ui["expected_per_condition"],
        RIGHT_W if side else left_w,
    )

    if side:
        body = Table.grid(padding=(0, GAP))
        body.add_column(width=LEFT_W, no_wrap=True)
        body.add_column(width=RIGHT_W)
        body.add_row(left, summary_box)
        panel_w = SIDE_WIDTH
    else:
        body = Group(left, Text(""), summary_box)
        panel_w = min(console_width, STACKED_WIDTH)

    return Panel(
        body,
        border_style=BLUE,
        box=box.ROUNDED,
        padding=(0, 2),
        width=panel_w,
    )

class DynamicDashboard:
    """Rebuild the dashboard whenever Rich refreshes the display."""

    def __init__(self, ui):
        self.ui = ui

    def __rich_console__(self, console, options):
        yield build_experiment_dashboard(self.ui)

def summarize_results(results):
    summary = {}

    for condition in CONDITIONS:
        condition_results = [
            result for result in results
            if result.condition == condition
        ]

        total = len(condition_results)

        execution_successes = sum(
            result.agent_success
            for result in condition_results
        )

        execution_failures = total - execution_successes

        evaluated = [
            result for result in condition_results
            if result.agent_success
            and result.evaluation_passed is not None
        ]

        evaluation_passed = sum(
            result.evaluation_passed is True
            for result in evaluated
        )

        evaluation_failed = len(evaluated) - evaluation_passed

        end_to_end_successes = evaluation_passed

        token_values = [
            result.agent_result.total_tokens
            for result in condition_results
            if result.agent_result.total_tokens is not None
        ]

        failure_categories = {}

        for result in condition_results:
            category = getattr(result.agent_result, "failure_category", None)

            if category:
                failure_categories[category] = (
                    failure_categories.get(category, 0) + 1
                )

        summary[condition] = {
            "total_runs": total,
            "execution_successes": execution_successes,
            "execution_failures": execution_failures,
            "execution_success_rate": (
                execution_successes / total if total else None
            ),
            "evaluated_runs": len(evaluated),
            "evaluation_passed_runs": evaluation_passed,
            "evaluation_failed_runs": evaluation_failed,
            "evaluation_pass_rate": (
                evaluation_passed / len(evaluated)
                if evaluated else None
            ),
            "end_to_end_successes": end_to_end_successes,
            "end_to_end_success_rate": (
                end_to_end_successes / total if total else None
            ),
            "passed_runs": end_to_end_successes,
            "failed_runs": total - end_to_end_successes,
            "pass_rate": (
                end_to_end_successes / total if total else None
            ),
            "failure_categories": failure_categories,
            "total_tokens": sum(token_values),
            "average_tokens": (
                sum(token_values) / len(token_values)
                if token_values else None
            ),
        }

    return summary


# ------------------------------------------------------------
# Experiment
# ------------------------------------------------------------

def run_experiment(
    task: BenchmarkTask,
    adapter,
    provider: str,
    skill_file: Path,
    control_file: Path,
    repetitions: int = 5,
    parallel: int = 1,
    runs_dir: Path | None = None,
    seed: int = 42,
    adapter_factory=None,
    provider_limits: dict[str, int] | None = None,
):
    if repetitions < 1:
        raise ValueError("Repetitions must be at least 1")

    if parallel < 1:
        raise ValueError("Parallel must be at least 1")


    provider_limits = provider_limits or {}

    for provider_name, limit in provider_limits.items():
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError(
                f"Provider limit for '{provider_name}' must be a positive integer"
            )

    provider_limit = provider_limits.get(provider, parallel)
    provider_semaphore = threading.BoundedSemaphore(
        min(provider_limit, parallel)
    )

    skill_file = Path(skill_file).resolve()
    control_file = Path(control_file).resolve()

    if not skill_file.is_file():
        raise FileNotFoundError(f"Skill file not found: {skill_file}")

    if not control_file.is_file():
        raise FileNotFoundError(
            f"Control file not found: {control_file}"
        )

    skill_hash = hashlib.sha256(
        skill_file.read_bytes()
    ).hexdigest()

    control_hash = hashlib.sha256(
        control_file.read_bytes()
    ).hexdigest()

    experiment_id = uuid.uuid4().hex

    runs_dir = (
        Path(runs_dir)
        if runs_dir is not None
        else get_default_runs_dir()
    )

    experiment_directory = (
        Path(runs_dir).resolve() / "experiments" / experiment_id
    )

    experiment_directory.mkdir(parents=True, exist_ok=True)

    manifest_file = experiment_directory / "experiment_manifest.json"

    manifest = {
        "experiment_id": experiment_id,
        "status": "running",
        "task_id": task.id,
        "provider": provider,
        "model": adapter.model,
        "repetitions": repetitions,
        "seed": seed,
        "conditions": list(CONDITIONS),
        "skill": {
            "file": str(skill_file),
            "sha256": skill_hash,
        },
        "control": {
            "file": str(control_file),
            "sha256": control_hash,
        },
        "execution_order": [],
    }

    manifest_file.write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )

    results = []
    execution_order = []

    rng = random.Random(seed)
    jobs = []

    for repetition in range(1, repetitions + 1):
        conditions = list(CONDITIONS)
        rng.shuffle(conditions)

        for condition in conditions:
            context_file = None

            if condition == "skill":
                context_file = skill_file
            elif condition == "control":
                context_file = control_file

            jobs.append((repetition, condition, context_file))

    console = Console()
    started_at = monotonic()

    # Shared state for the live dashboard (all access goes through the lock).
    ui = {
        "lock": threading.Lock(),
        "console": console,
        "task_id": task.id,
        "provider": provider,
        "model": adapter.model,
        "jobs": jobs,
        "parallel": parallel,
        "expected_per_condition": repetitions,
        "statuses": {
            (repetition, condition): "queued"
            for repetition, condition, _ in jobs
        },
        "errors": {},
        "started": {},
        "lanes": [[] for _ in range(parallel)],
        "results_by_job": {},
        "started_at": started_at,
        "ended_at": None,
        "finished": None,
    }

    statuses = ui["statuses"]
    errors = ui["errors"]
    results_by_job = ui["results_by_job"]
    lane_of = {}

    def claim_lane():
        name = threading.current_thread().name

        with ui["lock"]:
            if name not in lane_of:
                lane_of[name] = min(len(lane_of), parallel - 1)

            return lane_of[name]

    worker_adapters = threading.local()

    def get_worker_adapter():
        if not hasattr(worker_adapters, "adapter"):
            if adapter_factory is None:
                worker_adapters.adapter = adapter
            else:
                worker_adapters.adapter = adapter_factory()

        return worker_adapters.adapter    

    def execute_job(job):
        repetition, condition, context_file = job
        key = (repetition, condition)
        lane = claim_lane()

        with ui["lock"]:
            statuses[key] = "running"
            ui["started"][key] = monotonic()
            ui["lanes"][lane].append(key)

        with provider_semaphore:
            return run_task(
                task=task,
                adapter=get_worker_adapter(),
                provider=provider,
                runs_dir=experiment_directory / "runs",
                condition=condition,
                context_file=context_file,
            )

    try:
        with Live(
            DynamicDashboard(ui),
            console=console,
            refresh_per_second=8,
        ):
            try:
                with ThreadPoolExecutor(
                    max_workers=parallel,
                    thread_name_prefix="tameshi-worker",
                ) as executor:
                    future_to_job = {
                        executor.submit(execute_job, job): job
                        for job in jobs
                    }

                    for future in as_completed(future_to_job):
                        job = future_to_job[future]
                        repetition, condition, _ = job
                        key = (repetition, condition)

                        try:
                            result = future.result()
                        except Exception as error:
                            with ui["lock"]:
                                statuses[key] = "failed"
                                errors[key] = (
                                    f"{type(error).__name__}: {error}"
                                )
                            continue

                        with ui["lock"]:
                            results_by_job[key] = result

                            if not result.agent_success:
                                statuses[key] = "failed"
                                errors[key] = (
                                    getattr(
                                        result.agent_result,
                                        "failure_category",
                                        None,
                                    )
                                    or result.agent_result.error
                                    or "Agent execution failed"
                                )
                            elif result.evaluation_passed is True:
                                statuses[key] = "passed"
                            elif result.evaluation_passed is False:
                                statuses[key] = "test_failed"
                                errors[key] = (
                                    result.evaluation_error
                                    or "Evaluation tests failed"
                                )
                            else:
                                statuses[key] = "completed"

                ui["finished"] = "completed"

            except BaseException:
                ui["finished"] = "failed"
                raise

            finally:
                ui["ended_at"] = monotonic()

        results = [
            results_by_job[(repetition, condition)]
            for repetition, condition, _ in jobs
        ]

        for (repetition, condition, _), result in zip(jobs, results):
            execution_order.append({
                "trial": repetition,
                "condition": condition,
                "run_id": result.run_id,
            })

    except BaseException as error:
        manifest["status"] = "failed"
        manifest["execution_order"] = execution_order
        manifest["error"] = {
            "type": type(error).__name__,
            "message": str(error),
        }

        try:
            manifest_file.write_text(
                json.dumps(manifest, indent=2),
                encoding="utf-8",
            )
        except OSError:
            pass

        raise

    manifest["status"] = "completed"
    manifest["execution_order"] = execution_order

    manifest_file.write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )

    summary = summarize_results(results)

    experiment_record = {
        "experiment_id": experiment_id,
        "manifest_file": str(manifest_file),
        "task_id": task.id,
        "provider": provider,
        "model": adapter.model,
        "repetitions": repetitions,
        "seed": seed,
        "skill_file": str(skill_file),
        "control_file": str(control_file),
        "execution_order": execution_order,
        "summary": summary,
        "runs": [
            {
                "run_id": result.run_id,
                "condition": result.condition,
                "agent_success": result.agent_success,
                "evaluation_passed": result.evaluation_passed,
                "result_file": str(result.result_file),
                "failure_category": getattr(
                    result.agent_result,
                    "failure_category",
                    None,
                ),
                "end_to_end_success": (
                    result.agent_success
                    and result.evaluation_passed is True
                ),
            }
            for result in results
        ],
    }

    experiment_file = experiment_directory / "experiment.json"

    experiment_file.write_text(
        json.dumps(experiment_record, indent=2),
        encoding="utf-8",
    )

    return experiment_record