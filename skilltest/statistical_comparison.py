"""Paired statistical comparisons for Tameshi experiments."""

from __future__ import annotations

import random
from collections import defaultdict


CONDITIONS = ("baseline", "skill", "control")
COMPARISONS = (
    ("skill_vs_control", "control", "primary"),
    ("skill_vs_baseline", "baseline", "secondary"),
)


def _task_ids(experiment):
    tasks = experiment.get("tasks")

    if tasks is not None:
        if not isinstance(tasks, list) or not tasks:
            return None

        task_ids = []

        for item in tasks:
            if not isinstance(item, dict):
                return None

            task_id = item.get("task_id")

            if not isinstance(task_id, str) or not task_id:
                return None

            task_ids.append(task_id)

    else:
        task_id = experiment.get("task_id")

        if not isinstance(task_id, str) or not task_id:
            return None

        task_ids = [task_id]

    if len(set(task_ids)) != len(task_ids):
        return None

    return task_ids


def _execution_metadata(experiment):
    """Return run metadata and IDs whose metadata is ambiguous."""
    metadata = {}
    ambiguous = set()

    entries = experiment.get("execution_order", [])

    if not isinstance(entries, list):
        return metadata, ambiguous

    for item in entries:
        if not isinstance(item, dict):
            continue

        run_id = item.get("run_id")
        task_id = item.get("task_id")
        repetition = item.get("trial")
        condition = item.get("condition")

        if run_id is None:
            continue

        run_id = str(run_id)

        if (
            not isinstance(task_id, str)
            or not task_id
            or isinstance(repetition, bool)
            or not isinstance(repetition, int)
            or repetition < 1
            or condition not in CONDITIONS
        ):
            ambiguous.add(run_id)
            metadata.pop(run_id, None)
            continue

        value = (task_id, repetition, condition)

        if run_id in ambiguous:
            continue

        if run_id in metadata and metadata[run_id] != value:
            ambiguous.add(run_id)
            metadata.pop(run_id, None)
            continue

        metadata[run_id] = value

    return metadata, ambiguous


def _success_value(run):
    """Return 1/0 for valid observations, otherwise None."""
    if run.get("observation_valid", True) is not True:
        return None

    if "end_to_end_success" in run:
        success = run["end_to_end_success"]
    else:
        success = (
            run.get("agent_success") is True
            and run.get("evaluation_passed") is True
        )

    if not isinstance(success, bool):
        return None

    return int(success)


def _collect_observations(experiment):
    """Collect observations and identify ambiguous pair identities."""
    execution, ambiguous_run_ids = _execution_metadata(experiment)

    observations = {}
    duplicates = set()
    metadata_errors = set()
    observed_keys = set()

    runs = experiment.get("runs", [])

    if not isinstance(runs, list):
        runs = []

    for run in runs:
        if not isinstance(run, dict):
            continue

        run_id = run.get("run_id")
        run_id_key = str(run_id) if run_id is not None else None

        legacy = execution.get(run_id_key)

        task_id = run.get("task_id")
        repetition = run.get("repetition")
        condition = run.get("condition")

        if run_id_key in ambiguous_run_ids:
            if (
                isinstance(task_id, str)
                and isinstance(repetition, int)
                and not isinstance(repetition, bool)
                and repetition >= 1
                and condition in CONDITIONS
            ):
                metadata_errors.add(
                    (task_id, repetition, condition)
                )
            continue

        if legacy is not None:
            legacy_task, legacy_repetition, legacy_condition = legacy

            if (
                task_id is not None
                and task_id != legacy_task
            ) or (
                repetition is not None
                and repetition != legacy_repetition
            ) or (
                condition is not None
                and condition != legacy_condition
            ):
                if (
                    isinstance(task_id, str)
                    and isinstance(repetition, int)
                    and not isinstance(repetition, bool)
                    and repetition >= 1
                    and condition in CONDITIONS
                ):
                    metadata_errors.add(
                        (task_id, repetition, condition)
                    )

                metadata_errors.add(
                    (legacy_task, legacy_repetition, legacy_condition)
                )
                continue

            task_id = task_id or legacy_task
            repetition = (
                repetition
                if repetition is not None
                else legacy_repetition
            )
            condition = condition or legacy_condition

        if (
            not isinstance(task_id, str)
            or not task_id
            or isinstance(repetition, bool)
            or not isinstance(repetition, int)
            or repetition < 1
            or condition not in CONDITIONS
        ):
            continue

        key = (task_id, repetition, condition)
        observed_keys.add(key)

        if key in observations or key in duplicates:
            duplicates.add(key)
            observations.pop(key, None)
            continue

        observations[key] = _success_value(run)

    return (
        observations,
        duplicates,
        metadata_errors,
        observed_keys,
    )


def _collect_infrastructure_errors(experiment):
    errors = set()

    entries = experiment.get("infrastructure_errors", [])

    if not isinstance(entries, list):
        return errors

    for item in entries:
        if not isinstance(item, dict):
            continue

        task_id = item.get("task_id")
        repetition = item.get("repetition")
        condition = item.get("condition")

        if (
            isinstance(task_id, str)
            and task_id
            and isinstance(repetition, int)
            and not isinstance(repetition, bool)
            and repetition >= 1
            and condition in CONDITIONS
        ):
            errors.add((task_id, repetition, condition))

    return errors


def _percentile(sorted_values, probability):
    """Linearly interpolated percentile."""
    if not sorted_values:
        return None

    position = (len(sorted_values) - 1) * probability
    lower = int(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    fraction = position - lower

    return (
        sorted_values[lower] * (1 - fraction)
        + sorted_values[upper] * fraction
    )


def _bootstrap_ci(task_differences, resamples, seed):
    """Hierarchical bootstrap: tasks, then paired repetitions."""
    rng = random.Random(seed)
    task_ids = list(task_differences)
    estimates = []

    for _ in range(resamples):
        sampled_tasks = rng.choices(
            task_ids,
            k=len(task_ids),
        )

        sampled_task_means = []

        for task_id in sampled_tasks:
            differences = task_differences[task_id]

            sampled_repetitions = rng.choices(
                differences,
                k=len(differences),
            )

            sampled_task_means.append(
                sum(sampled_repetitions) / len(sampled_repetitions)
            )

        estimates.append(
            sum(sampled_task_means) / len(sampled_task_means)
        )

    estimates.sort()

    return (
        _percentile(estimates, 0.025) * 100,
        _percentile(estimates, 0.975) * 100,
    )


def _condition_coverage(
    task_ids,
    repetitions,
    condition,
    observations,
    duplicates,
    metadata_errors,
    infrastructure_errors,
    observed_keys,
):
    scheduled = len(task_ids) * repetitions
    observed = 0
    valid = 0
    invalid = 0
    infrastructure = 0
    metadata_conflicts = 0

    for task_id in task_ids:
        for repetition in range(1, repetitions + 1):
            key = (task_id, repetition, condition)

            if key in observed_keys:
                observed += 1

            if key in metadata_errors:
                metadata_conflicts += 1
            elif key in duplicates:
                invalid += 1
            elif key in infrastructure_errors:
                infrastructure += 1
            elif key not in observations:
                continue
            elif observations[key] is None:
                invalid += 1
            else:
                valid += 1

    missing = (
        scheduled
        - observed
        - infrastructure
        - metadata_conflicts
    )

    return {
        "scheduled": scheduled,
        "observed": observed,
        "valid": valid,
        "invalid": invalid,
        "infrastructure_failures": infrastructure,
        "metadata_conflicts": metadata_conflicts,
        "missing": max(0, missing),
        "observation_coverage": (
            observed / scheduled if scheduled else None
        ),
        "valid_coverage": (
            valid / scheduled if scheduled else None
        ),
    }


def _compare(
    task_ids,
    repetitions,
    observations,
    duplicates,
    metadata_errors,
    infrastructure_errors,
    observed_keys,
    comparator,
    priority,
    bootstrap_resamples,
    min_tasks,
    seed,
):
    scheduled_pairs = len(task_ids) * repetitions

    result = {
        "priority": priority,
        "comparator": comparator,
        "effect_pp": None,
        "ci_lower_pp": None,
        "ci_upper_pp": None,
        "verdict": "inconclusive",
        "inference_status": "unavailable",
        "contributing_tasks": 0,
        "matched_pairs": 0,
        "scheduled_pairs": scheduled_pairs,
        "excluded_pairs": scheduled_pairs,
        "pair_coverage": None,
        "condition_coverage": {},
        "exclusions_by_reason": {},
        "per_task": [],
    }

    conditions = ("skill", comparator)

    result["condition_coverage"] = {
        condition: _condition_coverage(
            task_ids,
            repetitions,
            condition,
            observations,
            duplicates,
            metadata_errors,
            infrastructure_errors,
            observed_keys,
        )
        for condition in conditions
    }

    task_differences = defaultdict(list)
    exclusions = defaultdict(int)
    matched_pairs = 0

    for task_id in task_ids:
        for repetition in range(1, repetitions + 1):
            skill_key = (task_id, repetition, "skill")
            comparator_key = (task_id, repetition, comparator)

            pair_keys = (skill_key, comparator_key)

            if any(key in metadata_errors for key in pair_keys):
                exclusions["metadata_conflict"] += 1
                continue

            if any(key in duplicates for key in pair_keys):
                exclusions["duplicate_observation"] += 1
                continue

            if any(key in infrastructure_errors for key in pair_keys):
                exclusions["infrastructure_failure"] += 1
                continue

            skill_value = observations.get(skill_key)
            comparator_value = observations.get(comparator_key)

            if skill_value is None and comparator_value is None:
                exclusions["both_observations_missing_or_invalid"] += 1
                continue

            if skill_value is None:
                if skill_key not in observations:
                    exclusions["skill_missing"] += 1
                else:
                    exclusions["skill_invalid"] += 1
                continue

            if comparator_value is None:
                if comparator_key not in observations:
                    exclusions["comparator_missing"] += 1
                else:
                    exclusions["comparator_invalid"] += 1
                continue

            task_differences[task_id].append(
                skill_value - comparator_value
            )
            matched_pairs += 1

    for task_id, differences in task_differences.items():
        task_mean = sum(differences) / len(differences)

        result["per_task"].append({
            "task_id": task_id,
            "effect_pp": task_mean * 100,
            "matched_pairs": len(differences),
        })

    result["per_task"].sort(key=lambda item: item["task_id"])

    contributing_tasks = len(task_differences)

    result.update({
        "contributing_tasks": contributing_tasks,
        "matched_pairs": matched_pairs,
        "excluded_pairs": scheduled_pairs - matched_pairs,
        "pair_coverage": (
            matched_pairs / scheduled_pairs
            if scheduled_pairs else None
        ),
        "exclusions_by_reason": dict(exclusions),
    })

    if not contributing_tasks:
        result["inference_status"] = "no_matched_pairs"
        return result

    task_means = [
        sum(values) / len(values)
        for values in task_differences.values()
    ]

    result["effect_pp"] = (
        sum(task_means) / len(task_means)
    ) * 100

    if contributing_tasks < min_tasks:
        result["inference_status"] = "insufficient_tasks"
        return result

    lower, upper = _bootstrap_ci(
        task_differences,
        resamples=bootstrap_resamples,
        seed=seed,
    )

    result["ci_lower_pp"] = lower
    result["ci_upper_pp"] = upper
    result["inference_status"] = "estimated"

    if lower > 0:
        result["verdict"] = "helped"
    elif upper < 0:
        result["verdict"] = "hurt"

    return result


def build_statistical_comparison(
    experiment,
    *,
    bootstrap_resamples=10_000,
    min_tasks=10,
    seed=None,
):
    """Build on-demand paired statistical comparisons."""
    if not isinstance(experiment, dict):
        raise TypeError("experiment must be a dictionary")

    if (
        isinstance(bootstrap_resamples, bool)
        or not isinstance(bootstrap_resamples, int)
        or bootstrap_resamples < 1
    ):
        raise ValueError("bootstrap_resamples must be a positive integer")

    if (
        isinstance(min_tasks, bool)
        or not isinstance(min_tasks, int)
        or min_tasks < 1
    ):
        raise ValueError("min_tasks must be a positive integer")

    if seed is None:
        seed = experiment.get("seed", 42)

    if isinstance(seed, bool) or not isinstance(seed, int):
        seed = 42

    task_ids = _task_ids(experiment)
    repetitions = experiment.get("repetitions")

    if (
        task_ids is None
        or isinstance(repetitions, bool)
        or not isinstance(repetitions, int)
        or repetitions < 1
    ):
        return {
            "schema_version": 1,
            "status": "unavailable",
            "method": "hierarchical_paired_bootstrap",
            "confidence_level": 0.95,
            "bootstrap_resamples": bootstrap_resamples,
            "sampling_unit": "task",
            "task_weighting": "equal",
            "equivalence_margin_pp": None,
            "unavailable_reason": (
                "Missing, duplicate, or invalid task/repetition schedule."
            ),
            "comparisons": {},
        }

    (
        observations,
        duplicates,
        metadata_errors,
        observed_keys,
    ) = _collect_observations(experiment)

    infrastructure_errors = _collect_infrastructure_errors(experiment)

    comparisons = {}

    for name, comparator, priority in COMPARISONS:
        comparisons[name] = _compare(
            task_ids,
            repetitions,
            observations,
            duplicates,
            metadata_errors,
            infrastructure_errors,
            observed_keys,
            comparator,
            priority,
            bootstrap_resamples,
            min_tasks,
            seed,
        )

    return {
        "schema_version": 1,
        "status": "available",
        "method": "hierarchical_paired_bootstrap",
        "confidence_level": 0.95,
        "bootstrap_resamples": bootstrap_resamples,
        "sampling_unit": "task",
        "task_weighting": "equal",
        "equivalence_margin_pp": None,
        "comparisons": comparisons,
    }