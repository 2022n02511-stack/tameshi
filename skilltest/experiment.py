
import json
import random
import uuid
from pathlib import Path

from skilltest.runner import run_task
from skilltest.task_loader import BenchmarkTask


CONDITIONS = ("baseline", "skill", "control")


def summarize_results(results):
    summary = {}

    for condition in CONDITIONS:
        condition_results = [
            result for result in results
            if result.condition == condition
        ]

        total = len(condition_results)

        passed = sum(
            result.agent_success
            and result.evaluation_passed is True
            for result in condition_results
        )

        token_values = [
            result.agent_result.total_tokens
            for result in condition_results
            if result.agent_result.total_tokens is not None
        ]

        summary[condition] = {
            "total_runs": total,
            "passed_runs": passed,
            "failed_runs": total - passed,
            "pass_rate": passed / total if total else None,
            "total_tokens": sum(token_values),
            "average_tokens": (
                sum(token_values) / len(token_values)
                if token_values else None
            ),
        }

    return summary


def run_experiment(
    task: BenchmarkTask,
    adapter,
    provider: str,
    skill_file: Path,
    control_file: Path,
    repetitions: int = 5,
    runs_dir: Path = Path("runs"),
    seed: int = 42,
):
    if repetitions < 1:
        raise ValueError("Repetitions must be at least 1")

    skill_file = Path(skill_file).resolve()
    control_file = Path(control_file).resolve()

    if not skill_file.is_file():
        raise FileNotFoundError(f"Skill file not found: {skill_file}")

    if not control_file.is_file():
        raise FileNotFoundError(
            f"Control file not found: {control_file}"
        )

    experiment_id = uuid.uuid4().hex

    experiment_directory = (
        Path(runs_dir).resolve() / "experiments" / experiment_id
    )

    experiment_directory.mkdir(parents=True, exist_ok=True)

    results = []
    execution_order = []

    rng = random.Random(seed)

    for repetition in range(1, repetitions + 1):
        conditions = list(CONDITIONS)
        rng.shuffle(conditions)

        for condition in conditions:
            context_file = None

            if condition == "skill":
                context_file = skill_file

            elif condition == "control":
                context_file = control_file

            print(
                f"\nExperiment {experiment_id[:8]} | "
                f"Trial {repetition}/{repetitions} | "
                f"Condition: {condition}"
            )

            result = run_task(
                task=task,
                adapter=adapter,
                provider=provider,
                runs_dir=experiment_directory / "runs",
                condition=condition,
                context_file=context_file,
            )

            results.append(result)

            execution_order.append({
                "trial": repetition,
                "condition": condition,
                "run_id": result.run_id,
            })

    summary = summarize_results(results)

    experiment_record = {
        "experiment_id": experiment_id,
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
            }
            for result in results
        ],
    }

    experiment_file = experiment_directory / "experiment.json"

    experiment_file.write_text(
        json.dumps(experiment_record, indent=2),
        encoding="utf-8",
    )

    print("\n========== EXPERIMENT SUMMARY ==========")

    for condition, metrics in summary.items():
        rate = metrics["pass_rate"]

        rate_display = (
            f"{rate:.1%}" if rate is not None else "N/A"
        )

        print(f"\n{condition.upper()}")
        print(f"Runs:          {metrics['total_runs']}")
        print(f"Passed:        {metrics['passed_runs']}")
        print(f"Failed:        {metrics['failed_runs']}")
        print(f"Pass rate:     {rate_display}")
        print(f"Total tokens:  {metrics['total_tokens']}")

    print(f"\nExperiment record: {experiment_file}")

    return experiment_record
