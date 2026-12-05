
import argparse

from skilltest.runner import run_task
from skilltest.experiment import run_experiment
from skilltest.task_loader import load_task
from skilltest.adapters.groq import GroqAdapter
from skilltest.adapters.gemini import GeminiAdapter
from skilltest.usage_report import display_usage_report


def main():
    parser = argparse.ArgumentParser(
        description="Run a SkillTest benchmark"
    )

    parser.add_argument(
        "--provider",
        choices=["groq", "gemini"],
        required=True,
    )

    parser.add_argument(
        "--task",
        default="tasks/hello_world",
    )

    parser.add_argument(
        "--model",
        default=None,
        help="Model ID to use",
    )

    parser.add_argument(
        "--runs-dir",
        default="runs",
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
        "--skill",
        help="Path to the skill document",
    )

    parser.add_argument(
        "--control",
        help="Path to the control document",
    )

    args = parser.parse_args()

    # Model-wide usage report.
    # This does not require provider credentials or API access.
    if args.usage:
        if not args.model:
            parser.error("--model is required with --usage")

        display_usage_report(
            runs_dir=args.runs_dir,
            provider=args.provider,
            model=args.model,
        )
        return

    # Initialize the selected provider.
    if args.provider == "groq":
        adapter = (
            GroqAdapter(model=args.model)
            if args.model
            else GroqAdapter()
        )
    else:
        adapter = (
            GeminiAdapter(model=args.model)
            if args.model
            else GeminiAdapter()
        )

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

    # Model-wide usage report.
    if args.usage:
        display_usage_report(
            runs_dir=args.runs_dir,
            provider=args.provider,
            model=adapter.model,
        )
        return        

    # Load the benchmark task.
    task = load_task(args.task)

    print(f"Task: {task.id}")
    print(f"Provider: {args.provider}")
    print(f"Model: {adapter.model}")

    # Experiment mode.
    if args.experiment:
        if not args.skill:
            parser.error("--skill is required with --experiment")

        if not args.control:
            parser.error("--control is required with --experiment")

        if args.repetitions < 1:
            parser.error("--repetitions must be at least 1")

        run_experiment(
            task=task,
            adapter=adapter,
            provider=args.provider,
            skill_file=args.skill,
            control_file=args.control,
            repetitions=args.repetitions,
            runs_dir=args.runs_dir,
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
