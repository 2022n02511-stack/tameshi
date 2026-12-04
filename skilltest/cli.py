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
    )

    parser.add_argument(
        "--runs-dir",
        default="runs",
    )

    args = parser.parse_args()

    task = load_task(args.task)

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

    print(f"Running task: {task.id}")
    print(f"Provider: {args.provider}")

    result = run_task(
        task=task,
        adapter=adapter,
        provider=args.provider,
        runs_dir=args.runs_dir,
    )

    print("\n========== BENCHMARK RESULT ==========")
    print(f"Provider:                     {result.provider}")
    print(f"Model:                        {result.model}")
    print(f"Agent execution successful: {result.agent_success}")
    print(f"Task tests passed:           {result.evaluation_passed}")
    print(f"Workspace:                   {result.workspace}")
    print(f"Result file:                 {result.result_file}")
    

    if result.evaluation_error:
        print(f"Evaluation error:            {result.evaluation_error}")

    print("\n========== EVALUATOR OUTPUT ==========")
    print(result.evaluation_output)


if __name__ == "__main__":
    main()