
from collections import defaultdict
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from skilltest.archive_report import (
    discover_archive,
    end_to_end_outcome,
)
import csv
from pathlib import Path



def build_comparison(runs_dir, provider=None, model=None):
    """Compare benchmark runs grouped by provider, model, and condition."""
    archive = discover_archive(
        runs_dir=runs_dir,
        provider=provider,
        model=model,
    )

    groups = defaultdict(list)

    for record in archive["runs"].values():
        key = (
            record.get("provider") or "Unknown",
            record.get("model") or "Unknown",
            record.get("condition") or "unspecified",
        )
        groups[key].append(record)

    comparisons = []

    for (provider_name, model_name, condition), records in sorted(groups.items()):
        outcomes = [
            end_to_end_outcome(record)
            for record in records
        ]
        evaluated = [value for value in outcomes if isinstance(value, bool)]

        durations = [
            record["agent_result"].get("duration_seconds")
            for record in records
            if isinstance(record.get("agent_result"), dict)
        ]
        durations = [
            value for value in durations
            if isinstance(value, (int, float))
            and not isinstance(value, bool)
        ]

        token_values = [
            record.get("_total_tokens")
            for record in records
        ]
        token_values = [
            value for value in token_values
            if isinstance(value, (int, float))
            and not isinstance(value, bool)
        ]

        comparisons.append({
            "provider": provider_name,
            "model": model_name,
            "condition": condition,
            "runs": len(records),
            "successful": sum(value is True for value in evaluated),
            "evaluated": len(evaluated),
            "success_rate": (
                sum(value is True for value in evaluated) / len(evaluated)
                if evaluated else None
            ),
            "average_duration": (
                sum(durations) / len(durations)
                if durations else None
            ),
            "average_tokens": (
                sum(token_values) / len(token_values)
                if token_values else None
            ),
        })

    return comparisons



def build_improvement_comparison(comparisons):
    """Compare skill results against baseline for each provider/model."""
    grouped = {}

    for item in comparisons:
        key = (item["provider"], item["model"])
        grouped.setdefault(key, {})[item["condition"]] = item

    results = []

    for (provider, model), conditions in sorted(grouped.items()):
        baseline = conditions.get("baseline")
        skill = conditions.get("skill")

        if baseline is None and skill is None:
            continue

        def difference(baseline_value, skill_value):
            if baseline_value is None or skill_value is None:
                return None
            return skill_value - baseline_value

        def improvement_percent(baseline_value, skill_value):
            if (
                baseline_value is None
                or skill_value is None
                or baseline_value == 0
            ):
                return None
            return (
                (baseline_value - skill_value)
                / baseline_value
            ) * 100

        results.append({
            "provider": provider,
            "model": model,
            "success_change": difference(
                baseline["success_rate"] if baseline else None,
                skill["success_rate"] if skill else None,
            ),
            "duration_improvement": improvement_percent(
                baseline["average_duration"] if baseline else None,
                skill["average_duration"] if skill else None,
            ),
            "token_reduction": improvement_percent(
                baseline["average_tokens"] if baseline else None,
                skill["average_tokens"] if skill else None,
            ),
        })

    return results


def display_comparison(
    runs_dir=None,
    provider=None,
    model=None,
):
    """Display a compact side-by-side comparison dashboard."""
    from skilltest.paths import get_default_runs_dir

    from rich import box
    from rich.columns import Columns
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table

    if runs_dir is None:
        runs_dir = get_default_runs_dir()

    comparisons = build_comparison(
        runs_dir=runs_dir,
        provider=provider,
        model=model,
    )

    console = Console()

    if not comparisons:
        console.print(
            Panel.fit(
                "[yellow]No benchmark runs found.[/yellow]",
                title="Benchmark Comparison",
                border_style="yellow",
            )
        )
        return

    total_runs = sum(item["runs"] for item in comparisons)
    successful = sum(item["successful"] for item in comparisons)
    evaluated = sum(item["evaluated"] for item in comparisons)
    unevaluated = total_runs - evaluated

    success_rate = successful / evaluated if evaluated else None

    rate_text = (
        f"[bold green]{success_rate:.1%}[/bold green]"
        if success_rate is not None
        else "[yellow]N/A[/yellow]"
    )

    
    # Compact comparison table.
    table = Table(
        box=box.SIMPLE_HEAVY,
        show_header=True,
        header_style="bold cyan",
        padding=(0, 1),
        expand=True,
    )

    table.add_column("Provider", no_wrap=True)
    table.add_column("Model", overflow="fold")
    table.add_column("Condition", no_wrap=True)
    table.add_column("Runs", justify="right", no_wrap=True)
    table.add_column("Success", justify="right", no_wrap=True)
    table.add_column("Time", justify="right", no_wrap=True)
    table.add_column("Tokens", justify="right", no_wrap=True)

    for item in comparisons:
        rate = (
            f"{item['success_rate']:.1%}"
            if item["success_rate"] is not None
            else "N/A"
        )

        duration = (
            f"{item['average_duration']:.2f}s"
            if item["average_duration"] is not None
            else "N/A"
        )

        tokens = (
            f"{item['average_tokens']:,.0f}"
            if item["average_tokens"] is not None
            else "N/A"
        )

        success_color = (
            "green"
            if item["success_rate"] is not None
            and item["success_rate"] >= 0.8
            else "yellow"
        )

        table.add_row(
            item["provider"],
            item["model"],
            item["condition"],
            str(item["runs"]),
            (
                f"[{success_color}]"
                f"{item['successful']}/{item['evaluated']} ({rate})"
                f"[/{success_color}]"
            ),
            duration,
            tokens,
        )

    # Overview panel.
    overview = Table(
        box=box.SIMPLE,
        show_header=False,
        padding=(0, 1),
        expand=True,
    )

    overview.add_column("Metric")
    overview.add_column("Value", justify="right")

    overview.add_row("Total runs", f"[bold]{total_runs}[/bold]")
    overview.add_row(
        "Successful",
        f"[bold green]{successful}[/bold green]",
    )
    overview.add_row("Evaluated", str(evaluated))
    overview.add_row(
        "Not evaluated",
        f"[yellow]{unevaluated}[/yellow]",
    )
    overview.add_row("Success rate", rate_text)
    overview.add_row("Configurations", str(len(comparisons)))

    # Give both columns matching heights.
    left = Panel(
        table,
        title="[bold cyan]Model Comparison[/bold cyan]",
        border_style="blue",
        padding=(0, 1),
        expand=True,
    )

    right = Panel(
        overview,
        title="[bold cyan]Benchmark Overview[/bold cyan]",
        border_style="blue",
        padding=(0, 1),
        expand=True,
    )

    content = Table.grid(expand=True, padding=(0, 1))
    content.add_column(ratio=4)
    content.add_column(ratio=1)

    content.add_row(left, right)

    dashboard = Panel(
        content,
        title="[bold white]TAMESHI | BENCHMARK DASHBOARD[/bold white]",
        subtitle="[dim]Provider and model performance[/dim]",
        border_style="blue",
        box=box.DOUBLE,
        padding=(1, 1),
        expand=True,
    )

    console.print(dashboard)


    # Baseline versus skill improvement analysis.
    improvements = build_improvement_comparison(comparisons)

    if improvements:
        impact_table = Table(
            title="[bold cyan]Baseline → Skill Impact[/bold cyan]",
            show_lines=True,
            header_style="bold cyan",
            expand=True,
        )

        impact_table.add_column("Provider")
        impact_table.add_column("Model")
        impact_table.add_column("Success Δ", justify="right")
        impact_table.add_column("Faster / Slower", justify="right")
        impact_table.add_column("Token Reduction", justify="right")

        def format_delta(value, suffix=""):
            if value is None:
                return "N/A"

            color = "green" if value > 0 else "red" if value < 0 else "yellow"
            sign = "+" if value > 0 else ""

            return f"[{color}]{sign}{value:.2f}{suffix}[/{color}]"

        for item in improvements:
            success = item["success_change"]

            impact_table.add_row(
                item["provider"],
                item["model"],
                format_delta(
                    success * 100 if success is not None else None,
                    " pp",
                ),
                format_delta(item["duration_improvement"], "%"),
                format_delta(item["token_reduction"], "%"),
            )

        console.print(impact_table)




def export_comparison_csv(
    runs_dir=None,
    provider=None,
    model=None,
    output_path=None,
):
    """Export grouped benchmark comparisons to CSV."""
    from skilltest.paths import get_default_runs_dir

    if runs_dir is None:
        runs_dir = get_default_runs_dir()

    comparisons = build_comparison(
        runs_dir=runs_dir,
        provider=provider,
        model=model,
    )

    improvements = build_improvement_comparison(comparisons)

    improvement_lookup = {
        (item["provider"], item["model"]): item
        for item in improvements
    }

    for item in comparisons:
        improvement = improvement_lookup.get(
            (item["provider"], item["model"]),
            {},
        )
        item.update(improvement)

    if output_path is None:
        output_path = (
            Path(runs_dir)
            / "reports"
            / "comparison"
            / "comparison.csv"
        )

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "provider",
        "model",
        "condition",
        "runs",
        "successful",
        "evaluated",
        "success_rate",
        "average_duration",
        "average_tokens",
        "success_change",
        "duration_improvement",
        "token_reduction",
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
        writer.writerows(comparisons)

    return output_path

