
import argparse
from skilltest.tool_registry import TOOL_DEFINITIONS
from skilltest.terminal_ui import display_startup
from skilltest.runner import run_task
from skilltest.experiment import (
    run_experiment,
    run_suite_experiment,
)
from skilltest.task_loader import load_task
from skilltest.suite_loader import load_suite
from skilltest.adapters.groq import GroqAdapter
from skilltest.adapters.gemini import GeminiAdapter
from skilltest.adapters.openai import OpenAIAdapter
from skilltest.adapters.claude import ClaudeAdapter
from skilltest.adapters.mistral import MistralAdapter
from skilltest.adapters.rate_limit import RequestRateLimiter
from skilltest.paths import (
    get_default_task_dir,
    get_default_runs_dir,
    resolve_skill_path,
    resolve_control_path,
    resolve_task_path
)
from skilltest.usage_report import display_usage_report
from skilltest.archive_report import display_archive_report
from skilltest.export_report import (
    export_json_report,
    export_html_report,
    export_txt_report,
    export_csv_report,
    export_individual_json_report,
    export_individual_csv_report,
    export_individual_txt_report,
    export_individual_html_report,
)
from skilltest.statistical_comparison import build_statistical_comparison
from skilltest.artifact_report import (
    display_experiment_artifacts,
    display_run_artifacts,
)
from importlib.metadata import PackageNotFoundError, version
from skilltest.report_manager import (
    discover_reports,
    filter_reports,
    resolve_report,
)
from rich.console import Console
from skilltest.comparison_report import export_comparison_csv
from skilltest.cli_errors import handle_cli_exception
import sys
from pathlib import Path

def non_negative_int(value):
    try:
        parsed = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be an integer")

    if parsed < 0:
        raise argparse.ArgumentTypeError("must be zero or greater")

    return parsed

def positive_int(value):
    try:
        parsed = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be an integer")

    if parsed < 1:
        raise argparse.ArgumentTypeError("must be greater than zero")

    return parsed

def get_version():
    try:
        return version("tameshi")
    except PackageNotFoundError:
        return "0.2.0"


def _main():
    parser = argparse.ArgumentParser(
        prog="tameshi",
        description="Run AI agent benchmarks with Tameshi",
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {get_version()}",
    )

    parser.add_argument(
        "--debug",
        action="store_true",
        help="Show full error tracebacks for debugging",
    )

    parser.add_argument(
        "--provider",
        choices=["groq", "gemini", "openai", "claude", "mistral"],
        default=None,
        help="Provider to use, or an optional archive filter",
    )

    parser.add_argument(
        "--task",
        default=None,
        help="Built-in task name (e.g. hello_world) or path to a task directory",
    )

    parser.add_argument(
        "--suite",
        default=None,
        help="Path to a directory containing multiple benchmark tasks",
    )

    parser.add_argument(
        "--model",
        default=None,
        help="Model ID to use, or an optional archive filter",
    )

    parser.add_argument(
        "--max-tool-calls",
        type=non_negative_int,
        default=10,
        help="Maximum agent tool calls per run (default: 10; use 0 to disable tools)",
    )

    parser.add_argument(
        "--rate-limit",
        dest="rate_limit",
        action="store_true",
        default=None,
        help="Enable provider request-rate pacing",
    )

    parser.add_argument(
        "--no-rate-limit",
        dest="rate_limit",
        action="store_false",
        default=None,
        help="Disable provider request-rate pacing",
    )

    parser.add_argument(
        "--rate-limit-rpm",
        type=positive_int,
        default=None,
        metavar="N",
        help="Maximum provider requests per minute (requires --rate-limit)",
    )

    parser.add_argument(
        "--runs-dir",
        default=str(get_default_runs_dir()),
        help="Directory for storing benchmark runs and reports",
    )

    parser.add_argument(
        "--list-models",
        action="store_true",
        help="List available models for the selected provider",
    )

    parser.add_argument(
        "--usage",
        action="store_true",
        help="Display historical usage for the selected provider and model",
    )

    parser.add_argument(
        "--archive",
        action="store_true",
        help="Display the global archive report",
    )

    parser.add_argument(
        "--export",
        choices=["json", "html", "txt", "csv"],
        help="Export the archive report instead of displaying it",
    )

    parser.add_argument(
        "--experiment",
        action="store_true",
        help="Run a baseline/skill/control experiment",
    )

    parser.add_argument(
        "--repetitions",
        type=int,
        default=5,
        help="Number of repetitions per experiment condition",
    )

    parser.add_argument(
        "--parallel",
        type=int,
        default=1,
        help="Maximum concurrent runs in an experiment (default: 1)",
    )

    parser.add_argument(
        "--max-runs",
        type=int,
        default=None,
        help="Maximum total scheduled runs in an experiment",
    )

    parser.add_argument(
        "--provider-limit",
        type=int,
        default=None,
        help="Maximum simultaneous runs for the selected provider",
    )

    parser.add_argument(
        "--skill",
        help="Built-in skill name (e.g. python) or path to a skill document",
    )

    parser.add_argument(
        "--control",
        help="Built-in control name (e.g. python) or path to a control document",
    )

    parser.add_argument(
        "--experiment-details",
        metavar="EXPERIMENT_ID",
        help="Display the complete artifact report for an experiment",
    )

    parser.add_argument(
        "--run-details",
        metavar="RUN_ID",
        help="Display the complete artifact report for an individual run",
    )

    parser.add_argument(
        "--full",
        action="store_true",
        help="Display complete prompts, responses, and tool arguments",
    )

    subparsers = parser.add_subparsers(dest="command")

    check_skill_parser = subparsers.add_parser(
        "check-skill",
        help="Evaluate whether a skill improves agent performance",
    )

    check_skill_parser.add_argument(
        "--skill",
        required=True,
        help="Path to the skill document",
    )

    check_skill_parser.add_argument(
        "--control",
        required=True,
        help="Built-in control name or path to a control document",
    )

    task_group = check_skill_parser.add_mutually_exclusive_group(required=True)

    task_group.add_argument(
        "--task",
        help="Built-in task name or path to a task directory",
    )

    task_group.add_argument(
        "--suite",
        help="Directory containing benchmark task directories",
    )

    check_skill_parser.add_argument(
        "--provider",
        required=True,
        choices=["groq", "gemini", "openai", "claude", "mistral"],
    )

    check_skill_parser.add_argument(
        "--model",
        required=True,
        help="Provider model ID",
    )

    check_skill_parser.add_argument(
        "--repetitions",
        type=positive_int,
        default=3,
        help="Repetitions per condition (default: 3)",
    )

    check_skill_parser.add_argument(
        "--parallel",
        type=positive_int,
        default=1,
        help="Maximum concurrent runs (default: 1)",
    )

    check_skill_parser.add_argument(
        "--max-tool-calls",
        type=non_negative_int,
        default=10,
    )

    check_skill_parser.add_argument(
        "--rate-limit",
        action="store_true",
        help="Enable provider request-rate pacing",
    )

    check_skill_parser.add_argument(
        "--rate-limit-rpm",
        type=positive_int,
        default=None,
    )

    check_skill_parser.add_argument(
        "--runs-dir",
        default=str(get_default_runs_dir()),
    )

    reports_parser = subparsers.add_parser(
        "reports",
        help="Discover and manage saved reports",
    )
    reports_subparsers = reports_parser.add_subparsers(
        dest="reports_command",
        required=True,
    )

    reports_list_parser = reports_subparsers.add_parser(
        "list",
        help="List saved reports",
    )
    reports_list_parser.add_argument(
        "--runs-dir",
        default=str(get_default_runs_dir()),
        help="Directory containing saved runs and reports",
    )

    reports_list_parser.add_argument(
        "--type",
        dest="report_type",
        choices=["benchmark_run", "benchmark_experiment"],
        help="Only show reports of this type",
    )

    show_parser = reports_subparsers.add_parser(
        "show",
        help="Show a report",
    )
    show_parser.add_argument(
        "report_id",
        help="Report ID",
    )
    show_parser.add_argument(
        "--runs-dir",
        default=str(get_default_runs_dir()),
        help="Directory containing Tameshi runs",
    )
    show_parser.add_argument(
        "--type",
        dest="report_type",
        choices=["benchmark_run", "benchmark_experiment"],
        help="Report type (required if the ID is ambiguous)",
    )
    show_parser.add_argument(
        "--full",
        action="store_true",
        help="Show full artifact details",
    )
    show_parser.add_argument(
        "--summary-only",
        action="store_true",
        help="Show the experiment audit without individual run details",
    )

    export_parser = reports_subparsers.add_parser(
        "export",
        help="Export a saved report",
    )
    export_parser.add_argument(
        "report_id",
        nargs="?",
        help="Report ID (required for individual reports)",
    )
    export_parser.add_argument(
        "--type",
        dest="report_type",
        required=True,
        choices=[
            "benchmark_run",
            "benchmark_experiment",
            "archive",
            "comparison",
        ],
        help="Type of report to export",
    )
    export_parser.add_argument(
        "--format",
        required=True,
        choices=["json", "html", "txt", "csv"],
        help="Export format",
    )
    export_parser.add_argument(
        "--runs-dir",
        default=str(get_default_runs_dir()),
        help="Directory containing Tameshi runs",
    )
    export_parser.add_argument(
        "--output",
        help="Optional output file path",
    )

    

    args = parser.parse_args()

    if args.command == "check-skill":
        rate_limiter = (
            RequestRateLimiter.from_rpm(args.rate_limit_rpm or 15)
            if args.rate_limit
            else None
        )
    elif args.rate_limit is True:
        rate_limiter = RequestRateLimiter.from_rpm(args.rate_limit_rpm or 15)
    elif args.rate_limit is False:
        rate_limiter = RequestRateLimiter()
    else:
        rate_limiter = None

    if args.command == "check-skill":
        if args.rate_limit_rpm is not None and not args.rate_limit:
            parser.error("--rate-limit-rpm requires --rate-limit")

        try:
            skill_file = resolve_skill_path(args.skill)
            control_file = resolve_control_path(args.control)

            if args.suite:
                suite_tasks = load_suite(args.suite)
                task = None
            else:
                task_path = resolve_task_path(args.task)
                task = load_task(task_path)
                suite_tasks = None

        except (FileNotFoundError, ValueError, OSError) as exc:
            parser.error(str(exc))

        adapters = {
            "groq": GroqAdapter,
            "gemini": GeminiAdapter,
            "openai": OpenAIAdapter,
            "claude": ClaudeAdapter,
            "mistral": MistralAdapter,
        }

        adapter_class = adapters[args.provider]

        def create_check_adapter():
            kwargs = {
                "model": args.model,
                "max_tool_calls": args.max_tool_calls,
            }

            if rate_limiter is not None:
                kwargs["rate_limiter"] = rate_limiter

            return adapter_class(**kwargs)

        adapter = create_check_adapter()

        experiment_kwargs = {
            "adapter": adapter,
            "provider": args.provider,
            "skill_file": skill_file,
            "control_file": control_file,
            "repetitions": args.repetitions,
            "parallel": args.parallel,
            "runs_dir": args.runs_dir,
            "adapter_factory": create_check_adapter,
        }

        if suite_tasks is not None:
            experiment = run_suite_experiment(
                tasks=suite_tasks,
                **experiment_kwargs,
            )
        else:
            experiment = run_experiment(
                task=task,
                **experiment_kwargs,
            )

        comparison = build_statistical_comparison(experiment)
        primary = comparison.get("comparisons", {}).get(
            "skill_vs_control", {}
        )

        console = Console()
        console.print("\n[bold #4C8DFF]========== SKILL CHECK ==========[/]")
        console.print(f"Experiment: {experiment['experiment_id']}")
        console.print(f"Provider: {args.provider}")
        console.print(f"Model: {adapter.model}")

        verdict = primary.get("verdict", "inconclusive")
        effect = primary.get("effect_pp")
        lower = primary.get("ci_lower_pp")
        upper = primary.get("ci_upper_pp")

        console.print(f"Contributing tasks: {primary.get('contributing_tasks', 0)}")
        console.print(f"Matched pairs: {primary.get('matched_pairs', 0)}")

        if effect is not None:
            console.print(f"Effect: {effect:+.2f} percentage points")

        if lower is not None and upper is not None:
            console.print(f"95% CI: [{lower:+.2f}, {upper:+.2f}] pp")
        else:
            console.print(
                f"Inference: {primary.get('inference_status', 'unavailable')}"
            )

        console.print(f"Verdict: [bold]{verdict.upper()}[/]")

        return int(
            experiment.get("status") != "completed"
            or comparison.get("status") != "available"
            or primary.get("inference_status") != "estimated"
            or verdict != "helped"
        )

    if args.command == "reports":
        if args.reports_command == "list":
            reports = filter_reports(
                discover_reports(args.runs_dir),
                report_type=args.report_type,
            )

            reports = [
                report for report in reports
                if report["type"] in {"benchmark_run", "benchmark_experiment"}
            ]

            console = Console()

            if not reports:
                console.print("[yellow]No reports found.[/]")
                return

            console.print(
                f"[bold bright_white]{'TYPE':<22}[/] "
                f"[bold bright_white]{'STATUS':<12}[/] "
                f"[bold bright_white]{'ID':<34}[/] "
                f"[bold bright_white]{'DATE':<25}[/]"
            )
            console.print("[dim]" + "-" * 95 + "[/]")

            type_colors = {
                "benchmark_run": "cyan",
                "benchmark_experiment": "blue",
            }

            status_colors = {
                "completed": "green",
                "failed": "red",
                "running": "yellow",
                "queued": "dim",
            }

            for report in reports:
                timestamp = report.get("timestamp") or "-"

                if isinstance(timestamp, (int, float)):
                    from datetime import datetime
                    timestamp = datetime.fromtimestamp(
                        timestamp
                    ).astimezone().isoformat(timespec="seconds")

                report_type = str(report["type"])
                status = str(report["status"] or "-")
                report_id = str(report["id"] or "-")

                type_color = type_colors.get(report_type, "white")
                status_color = status_colors.get(status, "white")

                console.print(
                    f"[{type_color}]{report_type:<22}[/] "
                    f"[{status_color}]{status:<12}[/] "
                    f"[bold]{report_id:<34}[/] "
                    f"[dim]{str(timestamp):<25}[/]"
                )

            console.print(f"\n[bold green]{len(reports)}[/] report(s) found.\n")
            return

        if args.reports_command == "show":
            reports = filter_reports(
                discover_reports(args.runs_dir),
                report_type=args.report_type,
            )

            reports = [
                report for report in reports
                if report["type"] in {
                    "benchmark_run",
                    "benchmark_experiment",
                }
            ]

            try:
                report = resolve_report(reports, args.report_id)
            except ValueError as exc:
                parser.error(str(exc))

            try:
                if report["type"] == "benchmark_experiment":
                    display_experiment_artifacts(
                        runs_dir=args.runs_dir,
                        experiment_id=report["id"],
                        full=args.full,
                        summary_only=args.summary_only,
                    )
                else:
                    display_run_artifacts(
                        runs_dir=args.runs_dir,
                        run_id=report["id"],
                        full=args.full,
                    )
            except ValueError as exc:
                parser.error(str(exc))

            return

        if args.reports_command == "export":
            if args.report_type in {"archive", "comparison"}:
                if args.report_id:
                    parser.error(
                        f"--type {args.report_type} does not accept a report ID"
                    )

                if args.report_type == "comparison":
                    if args.format != "csv":
                        parser.error(
                            "Comparison exports currently support CSV only"
                        )

                    output_path = export_comparison_csv(
                        runs_dir=args.runs_dir,
                        output_path=args.output,
                    )
                else:
                    exporters = {
                        "json": export_json_report,
                        "html": export_html_report,
                        "txt": export_txt_report,
                        "csv": export_csv_report,
                    }

                    output_path = exporters[args.format](
                        runs_dir=args.runs_dir,
                        output_path=args.output,
                    )

                print(
                    f"{args.report_type.title()} report exported to: "
                    f"{output_path}"
                )
                return

            if not args.report_id:
                parser.error(
                    f"--type {args.report_type} requires a report ID"
                )

            exporters = {
                "json": export_individual_json_report,
                "csv": export_individual_csv_report,
                "txt": export_individual_txt_report,
                "html": export_individual_html_report,
            }

            if args.format not in exporters:
                parser.error(
                    "Unsupported individual benchmark report format"
                )

            reports = filter_reports(
                discover_reports(args.runs_dir),
                report_type=args.report_type,
            )

            reports = [
                report
                for report in reports
                if report.get("type") in {
                    "benchmark_run",
                    "benchmark_experiment",
                }
            ]

            try:
                report = resolve_report(reports, args.report_id)

                output_path = exporters[args.format](
                    runs_dir=args.runs_dir,
                    report_id=report["id"],
                    report_type=report["type"],
                    output_path=args.output,
                )
            except ValueError as exc:
                parser.error(str(exc))

            print(
                f"{args.report_type.replace('_', ' ').title()} "
                f"exported to: {output_path}"
            )
            return

    if args.export and not args.archive:
        parser.error("--export requires --archive")

    # --------------------------------------------------------
    # General argument validation
    # --------------------------------------------------------

    artifact_report = bool(
        args.experiment_details or args.run_details
    )

    if args.full and not artifact_report:
        parser.error(
            "--full requires --experiment-details or --run-details"
        )

    if args.archive and (
        args.experiment
        or args.list_models
        or args.skill
        or args.control
        or args.full
        or args.usage
        or artifact_report
    ):
        parser.error(
            "--archive cannot be combined with other report "
            "or benchmark commands"
        )

    if args.usage and (
        args.experiment
        or args.list_models
        or args.skill
        or args.control
        or artifact_report
        or args.full
    ):
        parser.error(
            "--usage cannot be combined with other report "
            "or benchmark commands"
        )

    if artifact_report and (
        args.experiment
        or args.list_models
        or args.skill
        or args.control
    ):
        parser.error(
            "Artifact reports cannot be combined with benchmark commands"
        )

    if args.task and args.suite:
        parser.error("--task and --suite cannot be used together")

    if args.suite and not args.experiment:
        parser.error("--suite requires --experiment")    

    if args.experiment and args.list_models:
        parser.error(
            "--experiment cannot be combined with --list-models"
        )

    if args.skill and not args.experiment:
        parser.error("--skill requires --experiment")

    if args.control and not args.experiment:
        parser.error("--control requires --experiment")

    if args.experiment:
        if not args.skill:
            parser.error("--skill is required with --experiment")

        if not args.control:
            parser.error("--control is required with --experiment") 

        try:
            args.skill = resolve_skill_path(args.skill)
            args.control = resolve_control_path(args.control)
        except FileNotFoundError as exc:
            parser.error(str(exc))

        if args.repetitions < 1:
            parser.error("--repetitions must be at least 1")
        if args.parallel < 1:
            parser.error("--parallel must be at least 1")
        
        if args.max_runs is not None and args.max_runs < 1:
            parser.error("--max-runs must be at least 1")

        if args.max_runs is not None and not args.experiment:
            parser.error("--max-runs requires --experiment")       
        if args.provider_limit is not None and args.provider_limit < 1:
            parser.error("--provider-limit must be at least 1")

    # --------------------------------------------------------
    # Report-only commands
    # These do not require provider credentials or API access.
    # --------------------------------------------------------

    # Global archive report.
    if args.archive:
        exporters = {
            "json": export_json_report,
            "html": export_html_report,
            "txt": export_txt_report,
            "csv": export_csv_report,
        }

        if args.export:
            output_path = exporters[args.export](
                runs_dir=args.runs_dir,
                provider=args.provider,
                model=args.model,
            )
            print(
                f"{args.export.upper()} archive report exported to: "
                f"{output_path}"
            )
        else:
            display_archive_report(
                runs_dir=args.runs_dir,
                provider=args.provider,
                model=args.model,
            )
        return

    # Validate mutually exclusive artifact report options.
    if args.experiment_details and args.run_details:
        parser.error(
            "--experiment-details and --run-details cannot be used together"
        )

    # Individual experiment artifact report.
    if args.experiment_details:
        try:
            display_experiment_artifacts(
                runs_dir=args.runs_dir,
                experiment_id=args.experiment_details,
                full=args.full,
            )
        except ValueError as exc:
            parser.error(str(exc))

        return

    # Individual run artifact report.
    if args.run_details:
        try:
            display_run_artifacts(
                runs_dir=args.runs_dir,
                run_id=args.run_details,
                full=args.full,
            )
        except ValueError as exc:
            parser.error(str(exc))

        return

    # Model-wide usage report.
    if args.usage:
        if not args.provider:
            parser.error("--provider is required with --usage")

        if not args.model:
            parser.error("--model is required with --usage")

        display_usage_report(
            runs_dir=args.runs_dir,
            provider=args.provider,
            model=args.model,
        )
        return

    # --------------------------------------------------------
    # Benchmark commands
    # These require a provider.
    # --------------------------------------------------------

    if not args.provider:
        parser.error(
            "--provider is required unless using a report-only command"
        )
  

        # Initialize the selected provider.
    adapters = {
        "groq": GroqAdapter,
        "gemini": GeminiAdapter,
        "openai": OpenAIAdapter,
        "claude": ClaudeAdapter,
        "mistral": MistralAdapter,
    }

    adapter_class = adapters[args.provider]

    rate_limiter = (
        RequestRateLimiter.from_rpm(args.rate_limit_rpm or 15)
        if args.rate_limit
        else None
    )

    def create_adapter():
        kwargs = {
            "max_tool_calls": args.max_tool_calls,
        }

        if args.model:
            kwargs["model"] = args.model

        if rate_limiter is not None:
            kwargs["rate_limiter"] = rate_limiter

        return adapter_class(**kwargs)


    # List available models without requiring a benchmark task.
    if args.list_models:
        adapter = create_adapter()

        print(f"\nAvailable {args.provider.capitalize()} models:\n")

        for model in adapter.list_models():
            print(f"  {model}")

        return

    # Resolve and load benchmark task(s) before provider initialization.
    task = None
    suite_tasks = None

    if args.suite:
        try:
            suite_tasks = load_suite(args.suite)
        except (FileNotFoundError, ValueError, OSError) as exc:
            parser.error(str(exc))

    else:
        task_path = args.task or str(get_default_task_dir())

        try:
            task_path = resolve_task_path(task_path)
        except FileNotFoundError as exc:
            parser.error(str(exc))

        task = load_task(task_path)

    adapter = create_adapter()

    # Validate the selected model.
    if args.model:
        available_models = set(adapter.list_models())

        if args.model not in available_models:
            parser.error(
                f"Model '{args.model}' is not available "
                f"through your {args.provider.capitalize()} account. "
                "Run with --list-models to see available models."
            )


    # Display the welcome screen only on the first launch.
    welcome_marker = get_default_runs_dir().parent / ".welcome-shown"

    if not welcome_marker.exists():
        display_startup(
            version=get_version(),
            task_id=(
                f"suite: {Path(args.suite).name}"
                if suite_tasks is not None
                else task.id
            ),
            tool_count=len(TOOL_DEFINITIONS),
        )

        welcome_marker.parent.mkdir(parents=True, exist_ok=True)
        welcome_marker.touch()

    console = Console()

    if suite_tasks is not None:
        console.print(
            f"[bold #4C8DFF]Suite:[/] "
            f"[bold]{Path(args.suite).name}[/]"
        )
        console.print(
            f"[bold #4C8DFF]Tasks:[/] {len(suite_tasks)}"
        )
    else:
        console.print(
            f"[bold #4C8DFF]Task:[/] [bold]{task.id}[/]"
        )
    console.print(f"[bold #4C8DFF]Provider:[/] {args.provider}")
    console.print(f"[bold #4C8DFF]Model:[/] {adapter.model}")

       # Experiment mode.
    if args.experiment:
        experiment_kwargs = {
            "adapter": adapter,
            "provider": args.provider,
            "skill_file": args.skill,
            "control_file": args.control,
            "repetitions": args.repetitions,
            "parallel": args.parallel,
            "runs_dir": args.runs_dir,
            "adapter_factory": create_adapter,
            "provider_limits": (
                {args.provider: args.provider_limit}
                if args.provider_limit is not None
                else None
            ),
            "max_runs": args.max_runs,
        }

        if suite_tasks is not None:
            run_suite_experiment(
                tasks=suite_tasks,
                **experiment_kwargs,
            )
        else:
            run_experiment(
                task=task,
                **experiment_kwargs,
            )

        return

    # Ordinary single-task mode.
    console.print("\n[yellow]Running single benchmark...[/]")

    result = run_task(
        task=task,
        adapter=adapter,
        provider=args.provider,
        runs_dir=args.runs_dir,
    )


    execution_color = "green" if result.agent_success else "red"

    if result.evaluation_passed is None:
        evaluation_text = "[yellow]Skipped[/]"
    else:
        evaluation_color = "green" if result.evaluation_passed else "red"
        evaluation_text = (
            f"[{evaluation_color}]{result.evaluation_passed}[/]"
        )

    end_to_end_success = (
        result.agent_success and result.evaluation_passed is True
    )
    end_to_end_color = "green" if end_to_end_success else "red"

    console.print("\n[bold #4C8DFF]========== BENCHMARK RESULT ==========[/]")
    console.print(
        f"Agent execution successful: [{execution_color}]{result.agent_success}[/]"
    )
    console.print(f"Task tests passed:           {evaluation_text}")
    console.print(
        f"End-to-end success:          [{end_to_end_color}]{end_to_end_success}[/]"
    )
    console.print(f"Provider:                    {result.provider}")
    console.print(f"Model:                       {result.model}")
    console.print(f"Workspace:                   {result.workspace}")
    console.print(f"Result file:                 {result.result_file}")

    if result.evaluation_error:
        console.print(
            f"[yellow]Evaluation error: {result.evaluation_error}[/]"
        )

    console.print("\n[bold #4C8DFF]========== EVALUATOR OUTPUT ==========[]")
    console.print(result.evaluation_output)

def main():
    debug = "--debug" in sys.argv[1:]

    try:
        return _main()
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130
    except Exception as error:
        return handle_cli_exception(
            error,
            debug=debug,
            command="tameshi",
        )

if __name__ == "__main__":
    main()
