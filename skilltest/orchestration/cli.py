
import argparse
from pathlib import Path

from skilltest.paths import get_default_runs_dir, get_resource_path
from skilltest.task_loader import load_task
from skilltest.comparison_report import (
    display_comparison,
    export_comparison_csv,
)
from skilltest.orchestration.analysis_manifest import (
    load_analysis_manifest,
)
from skilltest.orchestration.analysis_runner import run_analysis_agents
from skilltest.orchestration.dashboard import AgentDashboard
from skilltest.orchestration.models import AgentConfig
from skilltest.orchestration.runner import run_agents


def run_agents_with_dashboard(
    configs,
    *,
    mode,
    parallel=3,
    runs_dir=None,
    provider_limits=None,
):
    dashboard = AgentDashboard()

    with dashboard:
        result = run_agents(
            configs,
            mode=mode,
            parallel=parallel,
            runs_dir=runs_dir,
            provider_limits=provider_limits,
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

    subparsers = parser.add_subparsers(
        dest="mode",
        required=True,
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

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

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
                provider_limits=dict(args.provider_limit),
            )

        except KeyboardInterrupt:
            print("\nAnalysis interrupted.")
            return 130

        except Exception as error:
            parser.error(str(error))

        completed = sum(
            agent.status == "completed"
            for agent in result.agents
        )

        failed = sum(
            agent.status == "failed"
            for agent in result.agents
        )

        print(
            f"\nAnalysis complete: {completed} completed, "
            f"{failed} failed."
        )
        print(f"Results directory: {result.results_dir}")

        for agent in result.agents:
            print(f"\n[{agent.agent_id}] {agent.status}")

            if agent.error:
                print(f"Error: {agent.error}")

            if agent.response:
                print(agent.response)

        return 1 if failed else 0

    if args.parallel < 1:
        parser.error("--parallel must be at least 1")

    if args.max_tool_calls < 0:
        parser.error("--max-tool-calls cannot be negative")

    provider_limits = dict(args.provider_limit)

    if args.mode == "same-task":
        try:
            task = resolve_task(args.task)
        except Exception as error:
            parser.error(str(error))

        try:
            agents = [parse_agent(value) for value in args.agent]
        except argparse.ArgumentTypeError as error:
            parser.error(str(error))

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
            parser.error(str(error))

        mode = "different_tasks"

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
        )

    except KeyboardInterrupt:
        print("\nOrchestration interrupted.")
        return 130

    completed = sum(
        agent.status == "completed"
        for agent in result.agents
    )

    failed = sum(
        agent.status == "failed"
        for agent in result.agents
    )

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
