
import argparse
import json
from pathlib import Path
from datetime import datetime
from skilltest.paths import get_default_runs_dir, get_resource_path
from skilltest.task_loader import load_task
from skilltest.comparison_report import (
    display_comparison,
    export_comparison_csv,
)
from skilltest.orchestration.analysis_manifest import (
    load_analysis_manifest,
)
from skilltest.orchestration.analysis_runner import (
    AnalysisAgentExecution,
    AnalysisRunResult,
    run_analysis_agents,
)
from skilltest.orchestration.dashboard import AgentDashboard
from skilltest.orchestration.models import AgentConfig
from skilltest.orchestration.runner import run_agents
from skilltest.orchestration.report_dashboard import (
    display_orchestration_report,
)
from skilltest.orchestration.report_export import (
    export_orchestration_json,
    export_orchestration_html,
    export_orchestration_txt,
    export_orchestration_csv,
)
from skilltest.orchestration.analysis_report_export import (
    export_analysis_json,
    export_analysis_html,
    export_analysis_txt,
    export_analysis_csv,
)
from skilltest.orchestration.analysis_report_dashboard import (
    display_analysis_report,
)
from skilltest.report_manager import (
    discover_reports,
    filter_reports,
    resolve_report,
)
from skilltest.cli_errors import handle_cli_exception
import sys
from skilltest.cli_errors import (
    format_cli_error,
    handle_cli_exception,
)
from skilltest.orchestration.terminal_ui import display_agents_startup
from rich.console import Console
from skilltest.adapters.rate_limit import RequestRateLimiter
from skilltest.orchestration.runner import ADAPTERS, run_agents




def initialize_agents_config(output_path="agents.json", force=False):
    output_path = Path(output_path).expanduser()

    if output_path.exists() and not force:
        raise FileExistsError(
            f"{output_path} already exists. "
            "Use --force to overwrite it."
        )

    template_path = get_resource_path("agents.example.json")

    if not template_path.is_file():
        raise FileNotFoundError(
            "Bundled agents.example.json template was not found."
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        template_path.read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    return output_path

def run_agents_with_dashboard(
    configs,
    *,
    mode,
    parallel=3,
    runs_dir=None,
    provider_limits=None,
    rate_limiters=None,
):
    dashboard = AgentDashboard()

    with dashboard:
        result = run_agents(
            configs,
            mode=mode,
            parallel=parallel,
            runs_dir=runs_dir,
            provider_limits=provider_limits,
            rate_limiters=rate_limiters,
            on_update=dashboard,
        )

        dashboard.finalize()

    return result


def resolve_task(task_value):
    """Resolve a bundled task ID or a custom task directory."""
    candidate = Path(task_value).expanduser()

    if not candidate.exists():
        candidate = get_resource_path("tasks", task_value)

    if not candidate.is_dir():
        raise ValueError(f"Task directory not found: {task_value}")

    return load_task(candidate)


def parse_agent(value):
    """Parse provider:model."""
    parts = value.split(":", 1)

    if len(parts) != 2 or not all(part.strip() for part in parts):
        raise argparse.ArgumentTypeError(
            "Agent must use provider:model format"
        )

    return parts[0].strip().lower(), parts[1].strip()


def parse_assignment(value):
    """Parse provider:model:task."""
    parts = value.split(":", 2)

    if len(parts) != 3 or not all(part.strip() for part in parts):
        raise argparse.ArgumentTypeError(
            "Assignment must use provider:model:task format"
        )

    return (
        parts[0].strip().lower(),
        parts[1].strip(),
        parts[2].strip(),
    )

def positive_int(value):
    try:
        parsed = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be an integer")

    if parsed < 1:
        raise argparse.ArgumentTypeError("must be greater than zero")

    return parsed

def parse_provider_limit(value):
    """Parse provider=limit."""
    try:
        provider, limit = value.split("=", 1)
        limit = int(limit)

        if not provider.strip() or limit < 1:
            raise ValueError

        return provider.strip().lower(), limit

    except ValueError:
        raise argparse.ArgumentTypeError(
            "Provider limit must use provider=positive_integer format"
        )


def build_parser():
    parser = argparse.ArgumentParser(
        prog="tameshi-agents",
        description="Run multiple AI agents concurrently.",
    )

    parser.add_argument(
        "--debug",
        action="store_true",
        help="Show full error tracebacks for debugging",
    )

    subparsers = parser.add_subparsers(
        dest="mode",
        required=True,
    )

    export_parser = subparsers.add_parser(
        "export",
        help="Export an existing orchestration report",
    )

    export_parser.add_argument(
        "--report",
        required=True,
        type=Path,
        help="Path to an existing orchestration report JSON file",
    )

    export_parser.add_argument(
        "--format",
        required=True,
        choices=["json", "html", "txt", "csv"],
        help="Export format",
    )

    export_parser.add_argument(
        "--output",
        type=Path,
        help="Optional output file path",
    )


    reports = subparsers.add_parser(
        "reports",
        help="Discover, view, and export saved agent reports.",
    )

    report_commands = reports.add_subparsers(
        dest="reports_command",
        required=True,
    )

    reports_list = report_commands.add_parser(
        "list",
        help="List saved analysis and orchestration reports.",
    )
    reports_list.add_argument(
        "--type",
        dest="report_type",
        choices=["analysis", "orchestration"],
    )

    reports_show = report_commands.add_parser(
        "show",
        help="Display a saved report.",
    )
    reports_show.add_argument("report_id", help="Report ID or 'latest'.")
    reports_show.add_argument(
        "--type",
        dest="report_type",
        choices=["analysis", "orchestration"],
    )

    reports_export = report_commands.add_parser(
        "export",
        help="Export a saved report.",
    )
    reports_export.add_argument("report_id", help="Report ID or 'latest'.")
    reports_export.add_argument(
        "--type",
        dest="report_type",
        choices=["analysis", "orchestration"],
    )
    reports_export.add_argument(
        "--format",
        required=True,
        choices=["json", "html", "txt", "csv"],
    )
    reports_export.add_argument("--output", type=Path)

    for command in (reports_list, reports_show, reports_export):
        command.add_argument(
            "--runs-dir",
            type=Path,
            default=None,
        )


    init = subparsers.add_parser(
        "init",
        help="Create a starter agents.json configuration.",
    )

    init.add_argument(
        "--output",
        default="agents.json",
        help="Output configuration path (default: agents.json).",
    )

    init.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing configuration.",
    )

    compare = subparsers.add_parser(
        "compare",
        help="Compare benchmark results across providers and models.",
    )

    compare.add_argument(
        "--export",
        choices=["csv"],
        default=None,
        help="Export comparison results as CSV.",
    )

    compare.add_argument(
        "--output",
        default=None,
        help="Optional output CSV path.",
    )

    compare.add_argument(
        "--provider",
        default=None,
        help="Filter results by provider.",
    )

    compare.add_argument(
        "--model",
        default=None,
        help="Filter results by model.",
    )

    compare.add_argument(
        "--runs-dir",
        default=None,
        help="Directory containing benchmark results.",
    )

    analysis = subparsers.add_parser(
        "run",
        help="Run read-only multi-file agent analysis from a JSON manifest.",
    )

    analysis.add_argument(
        "--config",
        required=True,
        help="Path to the JSON analysis manifest.",
    )

    analysis.add_argument(
        "--runs-dir",
        default=None,
        help="Directory for analysis results.",
    )

    analysis.add_argument(
        "--provider-limit",
        action="append",
        type=parse_provider_limit,
        default=[],
        metavar="PROVIDER=LIMIT",
        help="Limit concurrent agents for a provider. Can be repeated.",
    )

    same_task = subparsers.add_parser(
        "same-task",
        help="Run multiple agents against the same task.",
    )

    same_task.add_argument(
        "--task",
        required=True,
        help="Task ID or custom task directory.",
    )

    same_task.add_argument(
        "--agent",
        action="append",
        required=True,
        metavar="PROVIDER:MODEL",
        help="Agent configuration. Can be repeated.",
    )

    different_tasks = subparsers.add_parser(
        "different-tasks",
        help="Assign a different task to each agent.",
    )

    different_tasks.add_argument(
        "--assignment",
        action="append",
        required=True,
        metavar="PROVIDER:MODEL:TASK",
        help="Agent assignment. Can be repeated.",
    )

    for command in (same_task, different_tasks):
        command.add_argument(
            "--parallel",
            type=int,
            default=3,
            help="Maximum number of concurrently running agents.",
        )

        command.add_argument(
            "--max-tool-calls",
            type=int,
            default=10,
            help="Maximum tool calls allowed per agent.",
        )

        command.add_argument(
            "--runs-dir",
            default=None,
            help="Directory for benchmark results.",
        )

        command.add_argument(
            "--provider-limit",
            action="append",
            type=parse_provider_limit,
            default=[],
            metavar="PROVIDER=LIMIT",
            help="Limit concurrent agents for a provider. Can be repeated.",
        )

        command.add_argument(
            "--rate-limit",
            dest="rate_limit",
            action="store_true",
            default=None,
            help="Enable provider request-rate pacing (default: 15 RPM).",
        )

        command.add_argument(
            "--no-rate-limit",
            dest="rate_limit",
            action="store_false",
            default=None,
            help="Disable provider request-rate pacing.",
        )

        command.add_argument(
            "--rate-limit-rpm",
            type=positive_int,
            default=None,
            metavar="N",
            help="Maximum provider requests per minute (requires --rate-limit).",
        )

    return parser


def format_report_timestamp(value):
    if value is None:
        return "-"

    try:
        if isinstance(value, (int, float)):
            timestamp = datetime.fromtimestamp(value).astimezone()
        else:
            try:
                timestamp = datetime.fromtimestamp(
                    float(value)
                ).astimezone()
            except (ValueError, TypeError):
                timestamp = datetime.fromisoformat(
                    str(value).replace("Z", "+00:00")
                ).astimezone()

        return timestamp.strftime("%Y-%m-%d %H:%M:%S %Z")

    except (ValueError, TypeError, OSError, OverflowError):
        return str(value)


def _main(debug=False):
    parser = build_parser()
    args = parser.parse_args()

    if (
        args.mode in {"same-task", "different-tasks"}
        and args.rate_limit_rpm is not None
        and not args.rate_limit
    ):
        parser.error("--rate-limit-rpm requires --rate-limit")

    if args.mode == "init":
        try:
            output_path = initialize_agents_config(
                args.output,
                force=args.force,
            )
        except Exception as error:
            if debug:
                raise
            parser.error(format_cli_error(error))

        display_agents_startup(version="0.2.0")    

        console = Console()

        console.print(f"[yellow]Created agent configuration: {output_path}[/]")
        console.print("[red]Edit the provider, model, task, and files before running the agents.[/]")
        return 0


    if args.mode == "reports":
        console = Console()
        runs_dir = (
            Path(args.runs_dir).expanduser()
            if args.runs_dir
            else get_default_runs_dir()
        )

        reports = filter_reports(discover_reports(runs_dir))
        reports = [
            report
            for report in reports
            if report.get("type") in {"analysis", "orchestration"}
        ]

        if args.reports_command == "list":
            reports = filter_reports(
                reports,
                report_type=args.report_type,
            )

            if not reports:
                console.print("[yellow]No agent reports found.[/]")
                return 0

            console.print(
                f"[bold bright_white]{'TYPE':<18} {'STATUS':<12} "
                f"{'ID':<34} DATE[/]"
            )
            console.print("[dim]" + "-" * 95 + "[/]")

            type_colors = {
                "analysis": "cyan",
                "orchestration": "blue",
            }

            status_colors = {
                "completed": "green",
                "failed": "red",
                "running": "yellow",
                "queued": "dim",
            }

            for report in reports:
                report_type = str(report.get("type") or "-")
                status = str(report.get("status") or "-")

                console.print(
                    f"[{type_colors.get(report_type, 'white')}]"
                    f"{report_type:<18}[/] "
                    f"[{status_colors.get(status, 'white')}]"
                    f"{status:<12}[/] "
                    f"[bold]{str(report.get('id') or '-'):<34}[/] "
                    f"[dim]{format_report_timestamp(report.get('timestamp'))}[/]"
                )

            console.print(
                f"\n[bold green]{len(reports)}[/] report(s) found."
            )
            return 0

        try:
            report = resolve_report(
                reports,
                args.report_id,
                report_type=args.report_type,
            )
        except ValueError as exc:
            parser.error(str(exc))
        report_path = Path(report["path"])

        if args.reports_command == "show":
            try:
                with report_path.open(
                    "r", encoding="utf-8"
                ) as file:
                    report_data = json.load(file)

                if report["type"] == "analysis":
                    display_analysis_report(report_data)
                else:
                    display_orchestration_report(report_data)

            except Exception as error:
                if debug:
                    raise
                parser.error(format_cli_error(error))

            return 0

        if args.reports_command == "export":
            exporters = {
                "analysis": {
                    "json": export_analysis_json,
                    "html": export_analysis_html,
                    "txt": export_analysis_txt,
                    "csv": export_analysis_csv,
                },
                "orchestration": {
                    "json": export_orchestration_json,
                    "html": export_orchestration_html,
                    "txt": export_orchestration_txt,
                    "csv": export_orchestration_csv,
                },
            }

            try:
                output = exporters[report["type"]][args.format](
                    report_path,
                    output_path=args.output,
                )
            except Exception as error:
                if debug:
                    raise
                parser.error(format_cli_error(error))

            print(f"Report exported: {output}")
            return 0



    if args.mode == "export":
        try:
            with Path(args.report).expanduser().open(
                "r", encoding="utf-8"
            ) as file:
                report_data = json.load(file)

            report_type = report_data.get("report_type")

            exporters = {
                "orchestration": {
                    "json": export_orchestration_json,
                    "html": export_orchestration_html,
                    "txt": export_orchestration_txt,
                    "csv": export_orchestration_csv,
                },
                "analysis": {
                    "json": export_analysis_json,
                    "html": export_analysis_html,
                    "txt": export_analysis_txt,
                    "csv": export_analysis_csv,
                },
            }

            if report_type not in exporters:
                raise ValueError(
                    f"Unsupported report type: {report_type!r}"
                )

            output = exporters[report_type][args.format](
                args.report,
                output_path=args.output,
            )
            print(f"Report exported: {output}")
            return 0

        except Exception as error:
            if debug:
                raise
            parser.error(format_cli_error(error))

    if args.mode == "compare":
        runs_dir = (
            Path(args.runs_dir).expanduser()
            if args.runs_dir
            else get_default_runs_dir()
        )

        if args.export == "csv":
            output_path = export_comparison_csv(
                runs_dir=runs_dir,
                provider=args.provider,
                model=args.model,
                output_path=args.output,
            )
            print(f"Comparison CSV exported to: {output_path}")
        else:
            display_comparison(
                runs_dir=runs_dir,
                provider=args.provider,
                model=args.model,
            )

        return 0

    if args.mode == "run":
        try:
            manifest = load_analysis_manifest(args.config)

            result = run_analysis_agents(
                manifest,
                output_dir=(
                    Path(args.runs_dir).expanduser()
                    if args.runs_dir
                    else None
                ),
                provider_limits={
                    **getattr(manifest, "provider_limits", {}),
                    **dict(args.provider_limit),
                },
            )

        except KeyboardInterrupt:
            print("\nAnalysis interrupted.")
            return 130

        except Exception as error:
            if debug:
                raise
            parser.error(format_cli_error(error))

        failed = sum(
            agent.status == "failed"
            for agent in result.agents
        )

        completed = sum(
            agent.status == "completed"
            for agent in result.agents
        )

        print(
            f"\nAnalysis complete: {completed} completed, {failed} failed."
        )

        summary_path = result.results_dir / "summary.json"

        if summary_path.is_file():
            with summary_path.open(encoding="utf-8") as file:
                summary = json.load(file)

            display_analysis_report(summary)
        else:
            print("\nAnalysis finished, but no summary report was found.")

            for agent in result.agents:
                print(f"\n[{agent.agent_id}] {agent.status}")

                if agent.response:
                    print(agent.response)

                if agent.error:
                    print(f"Error: {agent.error}")

        print(f"\nResults directory: {result.results_dir}")

        if result.summary_error:
            print(
                f"Warning: Failed to save run summary: "
                f"{result.summary_error}"
            )

        return 1 if failed or result.summary_error else 0

    if args.parallel < 1:
        parser.error("--parallel must be at least 1")

    if args.max_tool_calls < 0:
        parser.error("--max-tool-calls cannot be negative")

    provider_limits = dict(args.provider_limit)

    if args.mode == "same-task":
        try:
            task = resolve_task(args.task)
        except Exception as error:
            if debug:
                raise
            parser.error(format_cli_error(error))

        try:
            agents = [parse_agent(value) for value in args.agent]
        except argparse.ArgumentTypeError as error:
            parser.error(format_cli_error(error))

        configs = [
            AgentConfig(
                provider=provider,
                model=model,
                task=task,
                max_tool_calls=args.max_tool_calls,
            )
            for provider, model in agents
        ]

        mode = "same_task"

    else:
        configs = []

        try:
            assignments = [
                parse_assignment(value)
                for value in args.assignment
            ]

            for provider, model, task_value in assignments:
                task = resolve_task(task_value)

                configs.append(
                    AgentConfig(
                        provider=provider,
                        model=model,
                        task=task,
                        max_tool_calls=args.max_tool_calls,
                    )
                )

        except Exception as error:
            if debug:
                raise
            parser.error(format_cli_error(error))

        mode = "different_tasks"

    rate_limiters = None

    if args.rate_limit is True:
        rpm = args.rate_limit_rpm or 15
        rate_limiters = {
            provider: RequestRateLimiter.from_rpm(rpm)
            for provider in ADAPTERS
        }

    elif args.rate_limit is False:
        rate_limiters = {
            provider: RequestRateLimiter()
            for provider in ADAPTERS
        }

    try:
        result = run_agents_with_dashboard(
            configs,
            mode=mode,
            parallel=args.parallel,
            runs_dir=(
                Path(args.runs_dir).expanduser()
                if args.runs_dir
                else get_default_runs_dir()
            ),
            provider_limits=provider_limits,
            rate_limiters=rate_limiters,
        )

    except KeyboardInterrupt:
        print("\nOrchestration interrupted.")
        return 130

    if result.report_file is not None:
        try:
            with result.report_file.open(
                "r",
                encoding="utf-8",
            ) as file:
                report = json.load(file)

            display_orchestration_report(report)

        except Exception as error:
            print(
                "Warning: Could not display orchestration report: "
                f"{format_cli_error(error)}"
            )

    if result.report_error:
        print(
            "Warning: Could not save orchestration report: "
            f"{result.report_error}"
        )

    failed = sum(
        agent.status == "failed"
        for agent in result.agents
    )

    return 1 if failed or result.report_error else 0

def main():

    debug = "--debug" in sys.argv[1:]

    try:
        return _main(debug=debug)
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130
    except Exception as error:
        return handle_cli_exception(
            error,
            debug=debug,
            command="tameshi-agents",
        )

if __name__ == "__main__":
    raise SystemExit(main())
