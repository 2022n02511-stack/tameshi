import argparse

from skilltest.runner import run_task
from skilltest.task_loader import load_task
from skilltest.adapters.groq import GroqAdapter
from skilltest.adapters.gemini import GeminiAdapter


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

    args = parser.parse_args()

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

        # List models available through the selected provider.
    if args.list_models:
        print(f"\nAvailable {args.provider.capitalize()} models:\n")

        for model in adapter.list_models():
            print(f"  {model}")

        return

    task = load_task(args.task)

    if args.provider == "groq" and args.model:
        available_models = set(adapter.list_models())

        if args.model not in available_models:
            parser.error(
                f"Model '{args.model}' is not available "
                "through your Groq account. "
                "Run with --list-models to see available models."
            )
    if args.provider == "gemini" and args.model:
        available_models = set(adapter.list_models())

        if args.model not in available_models:
            parser.error(
                f"Model '{args.model}' is not available "
                "through your Gemini API key or does not support "
                "generateContent. "
                "Run with --provider gemini --list-models "
                "to see available models."
            )        

    print(f"Running task: {task.id}")
    print(f"Provider: {args.provider}")
    print(f"Model: {adapter.model}")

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