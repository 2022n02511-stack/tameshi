import pytest

from skilltest.statistical_comparison import (
    build_statistical_comparison,
)


def make_experiment(task_count=10, repetitions=2):
    tasks = [f"task-{i}" for i in range(task_count)]

    experiment = {
        "task_id": tasks[0] if task_count == 1 else None,
        "tasks": (
            [{"task_id": task} for task in tasks]
            if task_count > 1 else None
        ),
        "repetitions": repetitions,
        "seed": 42,
        "conditions": ["baseline", "skill", "control"],
        "runs": [],
        "execution_order": [],
        "infrastructure_errors": [],
    }

    for task in tasks:
        for repetition in range(1, repetitions + 1):
            outcomes = {
                "baseline": False,
                "control": False,
                "skill": True,
            }

            for condition, success in outcomes.items():
                run_id = f"{task}-{repetition}-{condition}"

                experiment["runs"].append({
                    "run_id": run_id,
                    "task_id": task,
                    "repetition": repetition,
                    "condition": condition,
                    "agent_success": success,
                    "evaluation_passed": success,
                    "end_to_end_success": success,
                    "observation_valid": True,
                })

                experiment["execution_order"].append({
                    "run_id": run_id,
                    "task_id": task,
                    "trial": repetition,
                    "condition": condition,
                })

    return experiment


def get_primary(experiment, **kwargs):
    return build_statistical_comparison(
        experiment,
        **kwargs,
    )["comparisons"]["skill_vs_control"]


def test_skill_improvement_is_detected():
    result = get_primary(make_experiment())

    assert result["effect_pp"] == pytest.approx(100)
    assert result["ci_lower_pp"] == pytest.approx(100)
    assert result["ci_upper_pp"] == pytest.approx(100)
    assert result["verdict"] == "helped"
    assert result["contributing_tasks"] == 10


def test_fewer_than_ten_tasks_has_no_inferential_ci():
    result = get_primary(
        make_experiment(task_count=5),
    )

    assert result["effect_pp"] == pytest.approx(100)
    assert result["ci_lower_pp"] is None
    assert result["ci_upper_pp"] is None
    assert result["verdict"] == "inconclusive"
    assert result["inference_status"] == "insufficient_tasks"


def test_invalid_observation_excludes_matched_pair():
    experiment = make_experiment()

    run = next(
        run for run in experiment["runs"]
        if run["condition"] == "control"
        and run["task_id"] == "task-0"
        and run["repetition"] == 1
    )
    run["observation_valid"] = False

    result = get_primary(experiment)

    assert result["matched_pairs"] == 19
    assert result["excluded_pairs"] == 1
    assert result["exclusions_by_reason"]["comparator_invalid"] == 1


def test_infrastructure_failure_excludes_pair():
    experiment = make_experiment()

    experiment["infrastructure_errors"].append({
        "task_id": "task-0",
        "repetition": 1,
        "condition": "control",
        "failure_category": "unexpected_runner_exception",
        "observation_valid": False,
    })

    result = get_primary(experiment)

    assert result["matched_pairs"] == 19
    assert result["excluded_pairs"] == 1
    assert result["exclusions_by_reason"]["infrastructure_failure"] == 1


def test_legacy_repetition_is_reconstructed_from_execution_order():
    experiment = make_experiment()

    for run in experiment["runs"]:
        run.pop("repetition")

    result = get_primary(experiment)

    assert result["matched_pairs"] == 20
    assert result["effect_pp"] == pytest.approx(100)


def test_bootstrap_is_deterministic():
    experiment = make_experiment()

    first = get_primary(experiment, seed=123)
    second = get_primary(experiment, seed=123)

    assert first["ci_lower_pp"] == second["ci_lower_pp"]
    assert first["ci_upper_pp"] == second["ci_upper_pp"]


def test_missing_schedule_metadata_is_reported():
    experiment = {
        "runs": [],
        "execution_order": [],
        "infrastructure_errors": [],
    }

    result = build_statistical_comparison(experiment)

    assert result["status"] == "unavailable"
    assert result["comparisons"] == {}
    assert result["unavailable_reason"]

def test_duplicate_task_ids_make_schedule_unavailable():
    experiment = make_experiment()
    experiment["tasks"].append({"task_id": "task-0"})

    result = build_statistical_comparison(experiment)

    assert result["status"] == "unavailable"
    assert result["comparisons"] == {}
    assert result["unavailable_reason"]


def test_conflicting_repetition_metadata_is_excluded():
    experiment = make_experiment()

    run = next(
        run for run in experiment["runs"]
        if run["condition"] == "skill"
        and run["task_id"] == "task-0"
        and run["repetition"] == 1
    )

    execution = next(
        item for item in experiment["execution_order"]
        if item["run_id"] == run["run_id"]
    )

    execution["trial"] = 2

    result = get_primary(experiment)

    assert result["matched_pairs"] == 18
    assert result["excluded_pairs"] == 2
    assert result["exclusions_by_reason"]["metadata_conflict"] == 2


def test_duplicate_observation_excludes_pair():
    experiment = make_experiment()

    original = next(
        item for item in experiment["runs"]
        if item["task_id"] == "task-0"
        and item["repetition"] == 1
        and item["condition"] == "skill"
    )

    experiment["runs"].append(original.copy())

    result = get_primary(experiment)

    assert result["matched_pairs"] == 19
    assert result["excluded_pairs"] == 1
    assert result["exclusions_by_reason"]["duplicate_observation"] == 1


def test_missing_observation_is_not_infrastructure_failure():
    experiment = make_experiment()

    experiment["runs"] = [
        run for run in experiment["runs"]
        if not (
            run["task_id"] == "task-0"
            and run["repetition"] == 1
            and run["condition"] == "control"
        )
    ]

    result = get_primary(experiment)

    assert result["matched_pairs"] == 19
    assert result["exclusions_by_reason"]["comparator_missing"] == 1
    assert "infrastructure_failure" not in result["exclusions_by_reason"]


def test_unequal_valid_repetitions_preserve_equal_task_weighting():
    experiment = make_experiment(task_count=10, repetitions=2)

    # Task 0 has one matched repetition with a +1 effect.
    # All other tasks have two matched repetitions with a -1 effect.
    for run in experiment["runs"]:
        if run["task_id"] == "task-0":
            if run["condition"] == "skill":
                run["end_to_end_success"] = True
            elif run["condition"] == "control":
                run["end_to_end_success"] = False
        else:
            if run["condition"] == "skill":
                run["end_to_end_success"] = False
            elif run["condition"] == "control":
                run["end_to_end_success"] = True

    # Exclude the second repetition for task 0 from both conditions.
    for run in experiment["runs"]:
        if run["task_id"] == "task-0" and run["repetition"] == 2:
            run["observation_valid"] = False

    result = get_primary(experiment)

    expected = (1 + (-1 * 9)) / 10 * 100
    assert result["effect_pp"] == pytest.approx(expected)
    assert result["matched_pairs"] == 19
    assert result["contributing_tasks"] == 10

def test_conflicting_execution_order_entries_are_excluded():
    experiment = make_experiment()

    run = next(
        item for item in experiment["runs"]
        if item["condition"] == "skill"
        and item["task_id"] == "task-0"
        and item["repetition"] == 1
    )
    execution = next(
        item for item in experiment["execution_order"]
        if item["run_id"] == run["run_id"]
    )

    conflicting = execution.copy()
    conflicting["trial"] = 2
    experiment["execution_order"].append(conflicting)

    result = get_primary(experiment)

    assert result["matched_pairs"] == 19
    assert result["exclusions_by_reason"]["metadata_conflict"] == 1


def test_condition_coverage_is_reported():
    experiment = make_experiment()

    run = next(
        item for item in experiment["runs"]
        if item["task_id"] == "task-0"
        and item["repetition"] == 1
        and item["condition"] == "control"
    )
    run["observation_valid"] = False

    result = get_primary(experiment)

    assert result["condition_coverage"]["skill"]["valid"] == 20
    assert result["condition_coverage"]["control"]["valid"] == 19
    assert result["condition_coverage"]["control"]["invalid"] == 1