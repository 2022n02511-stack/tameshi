
import json
import random
import uuid
from pathlib import Path
from skilltest.paths import get_default_runs_dir
from skilltest.runner import run_task
from skilltest.task_loader import BenchmarkTask
import hashlib
from concurrent.futures import ThreadPoolExecutor


CONDITIONS = ("baseline", "skill", "control")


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
):
    if repetitions < 1:
        raise ValueError("Repetitions must be at least 1")

    if parallel < 1:
        raise ValueError("Parallel must be at least 1")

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

    def execute_job(job):
        repetition, condition, context_file = job

        print(
            f"\nExperiment {experiment_id[:8]} | "
            f"Trial {repetition}/{repetitions} | "
            f"Condition: {condition}"
        )

        return run_task(
            task=task,
            adapter=adapter,
            provider=provider,
            runs_dir=experiment_directory / "runs",
            condition=condition,
            context_file=context_file,
        )

    try:
        with ThreadPoolExecutor(max_workers=parallel) as executor:
            # executor.map preserves the original job order in its results.
            results = list(executor.map(execute_job, jobs))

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

    print("\n========== EXPERIMENT SUMMARY ==========")

    for condition, metrics in summary.items():
        print(f"\n{condition.upper()}")
        print(f"Total runs:              {metrics['total_runs']}")
        print(f"Execution successes:     {metrics['execution_successes']}")
        print(f"Execution failures:      {metrics['execution_failures']}")
        print(f"Evaluated runs:          {metrics['evaluated_runs']}")
        print(f"Evaluation passed:       {metrics['evaluation_passed_runs']}")
        print(f"Evaluation failed:       {metrics['evaluation_failed_runs']}")

        execution_rate = metrics["execution_success_rate"]
        coding_rate = metrics["evaluation_pass_rate"]
        overall_rate = metrics["end_to_end_success_rate"]

        print(
            f"Execution success rate:  "
            f"{execution_rate:.1%}" if execution_rate is not None
            else "Execution success rate:  N/A"
        )
        print(
            f"Coding pass rate:        "
            f"{coding_rate:.1%}" if coding_rate is not None
            else "Coding pass rate:        N/A"
        )
        print(
            f"End-to-end success rate: "
            f"{overall_rate:.1%}" if overall_rate is not None
            else "End-to-end success rate: N/A"
        )

        print(f"Failure categories:      {metrics['failure_categories']}")
        print(f"Total tokens:            {metrics['total_tokens']}")

    return experiment_record
