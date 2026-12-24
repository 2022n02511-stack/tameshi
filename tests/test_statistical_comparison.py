import pytest
import random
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

def assert_coverage_balances(coverage):
    categories = (
        "valid",
        "invalid",
        "duplicate",
        "infrastructure_failures",
        "metadata_conflicts",
        "missing",
    )

    assert sum(coverage[key] for key in categories) == coverage["scheduled"]


def test_coverage_categories_account_for_every_slot():
    experiment = make_experiment()

    run = next(
        item for item in experiment["runs"]
        if item["task_id"] == "task-0"
        and item["repetition"] == 1
        and item["condition"] == "control"
    )
    run["observation_valid"] = False

    result = get_primary(experiment)

    for coverage in result["condition_coverage"].values():
        assert_coverage_balances(coverage)

    control = result["condition_coverage"]["control"]
    assert control["invalid"] == 1
    assert control["valid"] == 19
    assert control["missing"] == 0


def test_infrastructure_error_overlapping_observation_counts_once():
    experiment = make_experiment()

    experiment["infrastructure_errors"].append({
        "task_id": "task-0",
        "repetition": 1,
        "condition": "control",
    })

    result = get_primary(experiment)
    coverage = result["condition_coverage"]["control"]

    assert_coverage_balances(coverage)
    assert coverage["observed"] == 20
    assert coverage["infrastructure_failures"] == 1
    assert coverage["valid"] == 19
    assert coverage["missing"] == 0


def test_duplicate_and_infrastructure_overlap_counts_once():
    experiment = make_experiment()

    original = next(
        item for item in experiment["runs"]
        if item["task_id"] == "task-0"
        and item["repetition"] == 1
        and item["condition"] == "skill"
    )
    experiment["runs"].append(original.copy())

    experiment["infrastructure_errors"].append({
        "task_id": "task-0",
        "repetition": 1,
        "condition": "skill",
    })

    result = get_primary(experiment)
    coverage = result["condition_coverage"]["skill"]

    assert_coverage_balances(coverage)
    assert coverage["duplicate"] == 1
    assert coverage["infrastructure_failures"] == 0

def test_conflicting_legacy_metadata_excludes_candidate_slots():
    experiment = make_experiment()

    run = next(
        item for item in experiment["runs"]
        if item["task_id"] == "task-0"
        and item["repetition"] == 1
        and item["condition"] == "skill"
    )
    run.pop("repetition")

    execution = next(
        item for item in experiment["execution_order"]
        if item["run_id"] == run["run_id"]
    )

    conflicting = execution.copy()
    conflicting["trial"] = 2
    experiment["execution_order"].append(conflicting)

    result = get_primary(experiment)

    assert result["matched_pairs"] == 18
    assert result["excluded_pairs"] == 2
    assert result["exclusions_by_reason"]["metadata_conflict"] == 2

    coverage = result["condition_coverage"]["skill"]
    assert coverage["metadata_conflicts"] == 2
    assert_coverage_balances(coverage)

def test_both_missing_observations_have_distinct_reason():
    experiment = make_experiment()

    experiment["runs"] = [
        run for run in experiment["runs"]
        if not (
            run["task_id"] == "task-0"
            and run["repetition"] == 1
            and run["condition"] in ("skill", "control")
        )
    ]

    result = get_primary(experiment)

    assert result["exclusions_by_reason"]["both_missing"] == 1


def test_both_invalid_observations_have_distinct_reason():
    experiment = make_experiment()

    for run in experiment["runs"]:
        if (
            run["task_id"] == "task-0"
            and run["repetition"] == 1
            and run["condition"] in ("skill", "control")
        ):
            run["observation_valid"] = False

    result = get_primary(experiment)

    assert result["exclusions_by_reason"]["both_invalid"] == 1


def test_mixed_missing_and_invalid_observations_are_distinguished():
    experiment = make_experiment()

    experiment["runs"] = [
        run for run in experiment["runs"]
        if not (
            run["task_id"] == "task-0"
            and run["repetition"] == 1
            and run["condition"] == "skill"
        )
    ]

    control = next(
        run for run in experiment["runs"]
        if run["task_id"] == "task-0"
        and run["repetition"] == 1
        and run["condition"] == "control"
    )
    control["observation_valid"] = False

    result = get_primary(experiment)

    assert (
        result["exclusions_by_reason"]
        ["skill_missing_comparator_invalid"]
        == 1
    )

def test_pair_accounting_always_balances():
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

    assert (
        result["matched_pairs"] + result["excluded_pairs"]
        == result["scheduled_pairs"]
    )

    assert sum(
        result["exclusions_by_reason"].values()
    ) == result["excluded_pairs"]

def make_simulated_experiment(
    rng,
    *,
    task_count=20,
    repetitions=8,
    probability_skill_only=0.20,
    probability_control_only=0.05,
):
    """Generate paired outcomes with a known average treatment effect."""
    tasks = [f"simulation-task-{i}" for i in range(task_count)]

    experiment = {
        "task_id": None,
        "tasks": [{"task_id": task} for task in tasks],
        "repetitions": repetitions,
        "seed": 42,
        "conditions": ["baseline", "skill", "control"],
        "runs": [],
        "execution_order": [],
        "infrastructure_errors": [],
    }

    for task in tasks:
        for repetition in range(1, repetitions + 1):
            draw = rng.random()

            if draw < probability_skill_only:
                skill_success, control_success = True, False
            elif draw < (
                probability_skill_only + probability_control_only
            ):
                skill_success, control_success = False, True
            else:
                shared_success = rng.random() < 0.30
                skill_success = shared_success
                control_success = shared_success

            outcomes = {
                "baseline": control_success,
                "skill": skill_success,
                "control": control_success,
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


def test_bootstrap_interval_has_reasonable_coverage():
    true_effect_pp = 15.0
    covered = 0
    simulations = 100

    for simulation in range(simulations):
        rng = random.Random(10_000 + simulation)

        experiment = make_simulated_experiment(
            rng,
            probability_skill_only=0.20,
            probability_control_only=0.05,
        )

        result = get_primary(
            experiment,
            bootstrap_resamples=400,
            seed=20_000 + simulation,
        )

        lower = result["ci_lower_pp"]
        upper = result["ci_upper_pp"]

        assert lower is not None
        assert upper is not None

        if lower <= true_effect_pp <= upper:
            covered += 1

    coverage_rate = covered / simulations

    # Broad tolerance: this is a reliability sanity check,
    # not a claim of exact 95% calibration.
    assert coverage_rate >= 0.80


def test_bootstrap_has_reasonable_false_positive_rate():
    false_positives = 0
    simulations = 100

    for simulation in range(simulations):
        rng = random.Random(30_000 + simulation)

        experiment = make_simulated_experiment(
            rng,
            probability_skill_only=0.10,
            probability_control_only=0.10,
        )

        result = get_primary(
            experiment,
            bootstrap_resamples=400,
            seed=40_000 + simulation,
        )

        lower = result["ci_lower_pp"]
        upper = result["ci_upper_pp"]

        assert lower is not None
        assert upper is not None

        if lower > 0 or upper < 0:
            false_positives += 1

    false_positive_rate = false_positives / simulations

    # Allows Monte Carlo variation while catching substantial
    # inflation of the nominal 5% false-positive rate.
    assert false_positive_rate <= 0.15