
import argparse
from skilltest.tool_registry import TOOL_DEFINITIONS
from skilltest.terminal_ui import display_startup
from skilltest.runner import run_task
from skilltest.experiment import run_experiment
from skilltest.task_loader import load_task
from skilltest.adapters.groq import GroqAdapter
from skilltest.adapters.gemini import GeminiAdapter
from skilltest.adapters.openai import OpenAIAdapter
from skilltest.adapters.claude import ClaudeAdapter
from skilltest.adapters.mistral import MistralAdapter
from skilltest.paths import get_default_task_dir, get_default_runs_dir
from skilltest.usage_report import display_usage_report
from skilltest.archive_report import display_archive_report
from skilltest.export_report import (
    export_json_report,
    export_html_report,
    export_txt_report,
    export_csv_report
)

from skilltest.artifact_report import (
    display_experiment_artifacts,
    display_run_artifacts,
)
from importlib.metadata import PackageNotFoundError, version

def non_negative_int(value):
    try:
        parsed = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be an integer")

    if parsed < 0:
        raise argparse.ArgumentTypeError("must be zero or greater")

    return parsed


def get_version():
    try:
        return version("tameshi")
    except PackageNotFoundError:
        return "0.1.0"


def main():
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
        "--provider",
        choices=["groq", "gemini", "openai", "claude", "mistral"],
        default=None,
        help="Provider to use, or an optional archive filter",
    )

    parser.add_argument(
        "--task",
        default=str(get_default_task_dir()),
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
        "--runs-dir",
        default=str(get_default_runs_dir()),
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
        "--provider-limit",
        type=int,
        default=None,
        help="Maximum simultaneous runs for the selected provider",
    )

    parser.add_argument(
        "--skill",
        help="Path to the skill document",
    )

    parser.add_argument(
        "--control",
        help="Path to the control document",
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

    args = parser.parse_args()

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

        if args.repetitions < 1:
            parser.error("--repetitions must be at least 1")
        if args.parallel < 1:
            parser.error("--parallel must be at least 1")    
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


    def create_adapter():
        return adapter_class(
            **(
                {"model": args.model}
                if args.model
                else {}
            ),
            max_tool_calls=args.max_tool_calls,
        )


    adapter = create_adapter()

    # List available models.
    if args.list_models:
        print(f"\nAvailable {args.provider.capitalize()} models:\n")

        for model in adapter.list_models():
            print(f"  {model}")

        return

    # Validate the selected model.
    if args.model:
        available_models = set(adapter.list_models())

        if args.model not in available_models:
            parser.error(
                f"Model '{args.model}' is not available "
                f"through your {args.provider.capitalize()} account. "
                "Run with --list-models to see available models."
            )

    # Load the benchmark task.
    task = load_task(args.task)

    # Display the Tameshi startup dashboard.
    display_startup(
        version=get_version(),
        task_id=task.id,
        tool_count=len(TOOL_DEFINITIONS),
    )


    print(f"Task: {task.id}")
    print(f"Provider: {args.provider}")
    print(f"Model: {adapter.model}")

    # Experiment mode.
    if args.experiment:
        run_experiment(
            task=task,
            adapter=adapter,
            provider=args.provider,
            skill_file=args.skill,
            control_file=args.control,
            repetitions=args.repetitions,
            parallel=args.parallel,
            runs_dir=args.runs_dir,
            adapter_factory=create_adapter,
            provider_limits=(
                {args.provider: args.provider_limit}
                if args.provider_limit is not None
                else None
            ),
        )

        return

    # Ordinary single-task mode.
    print("\nRunning single benchmark...")

    result = run_task(
        task=task,
        adapter=adapter,
        provider=args.provider,
        runs_dir=args.runs_dir,
    )

    print("\n========== BENCHMARK RESULT ==========")
    print(f"Agent execution successful: {result.agent_success}")
    print(f"Task tests passed:           {result.evaluation_passed}")
    print(f"Provider:                    {result.provider}")
    print(f"Model:                       {result.model}")
    print(f"Workspace:                   {result.workspace}")
    print(f"Result file:                 {result.result_file}")

    if result.evaluation_error:
        print(f"Evaluation error:            {result.evaluation_error}")

    print("\n========== EVALUATOR OUTPUT ==========")
    print(result.evaluation_output)


if __name__ == "__main__":
    main()
