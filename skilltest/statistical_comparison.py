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
    """Return unambiguous metadata and candidate slots for ambiguous IDs."""
    metadata = {}
    candidates = defaultdict(set)
    ambiguous = set()

    entries = experiment.get("execution_order", [])

    if not isinstance(entries, list):
        return metadata, ambiguous, candidates

    for item in entries:
        if not isinstance(item, dict):
            continue

        run_id = item.get("run_id")
        if run_id is None:
            continue

        run_id = str(run_id)
        task_id = item.get("task_id")
        repetition = item.get("trial")
        condition = item.get("condition")

        valid = (
            isinstance(task_id, str)
            and bool(task_id)
            and isinstance(repetition, int)
            and not isinstance(repetition, bool)
            and repetition >= 1
            and condition in CONDITIONS
        )

        if not valid:
            ambiguous.add(run_id)
            metadata.pop(run_id, None)
            continue

        slot = (task_id, repetition, condition)
        candidates[run_id].add(slot)

        if run_id in ambiguous:
            continue

        if run_id in metadata and metadata[run_id] != slot:
            ambiguous.add(run_id)
            metadata.pop(run_id, None)
            continue

        metadata[run_id] = slot

    for run_id in ambiguous:
        metadata.pop(run_id, None)

    return metadata, ambiguous, candidates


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
    execution, ambiguous_run_ids, candidates = (
        _execution_metadata(experiment)
    )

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

        task_id = run.get("task_id")
        repetition = run.get("repetition")
        condition = run.get("condition")

        explicit_valid = (
            isinstance(task_id, str)
            and bool(task_id)
            and isinstance(repetition, int)
            and not isinstance(repetition, bool)
            and repetition >= 1
            and condition in CONDITIONS
        )

        explicit_slot = (
            (task_id, repetition, condition)
            if explicit_valid else None
        )

        if run_id_key in ambiguous_run_ids:
            possible_slots = candidates.get(run_id_key, set())

            # Explicit metadata can resolve a conflict if it matches
            # one of the conflicting execution-order candidates.
            if explicit_slot is not None and explicit_slot in possible_slots:
                metadata_errors.add(explicit_slot)
            else:
                metadata_errors.update(possible_slots)

                if explicit_slot is not None:
                    metadata_errors.add(explicit_slot)

            continue

        legacy = execution.get(run_id_key)

        if legacy is not None:
            if explicit_slot is not None and explicit_slot != legacy:
                metadata_errors.add(explicit_slot)
                metadata_errors.add(legacy)
                continue

            task_id, repetition, condition = legacy

        elif not explicit_valid:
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
    """Classify every scheduled slot exactly once."""
    counts = {
        "valid": 0,
        "invalid": 0,
        "duplicate": 0,
        "infrastructure_failures": 0,
        "metadata_conflicts": 0,
        "missing": 0,
    }

    observed = 0
    scheduled = len(task_ids) * repetitions

    for task_id in task_ids:
        for repetition in range(1, repetitions + 1):
            key = (task_id, repetition, condition)

            if key in observed_keys:
                observed += 1

            if key in metadata_errors:
                category = "metadata_conflicts"
            elif key in duplicates:
                category = "duplicate"
            elif key in infrastructure_errors:
                category = "infrastructure_failures"
            elif key not in observations:
                category = "missing"
            elif observations[key] is None:
                category = "invalid"
            else:
                category = "valid"

            counts[category] += 1

    return {
        "scheduled": scheduled,
        "observed": observed,
        **counts,
        "observation_coverage": (
            observed / scheduled if scheduled else None
        ),
        "valid_coverage": (
            counts["valid"] / scheduled if scheduled else None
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

    def slot_status(key):
        if key in metadata_errors:
            return "metadata_conflict"
        if key in duplicates:
            return "duplicate"
        if key in infrastructure_errors:
            return "infrastructure"
        if key not in observations:
            return "missing"
        if observations[key] is None:
            return "invalid"
        return "valid"

    for task_id in task_ids:
        for repetition in range(1, repetitions + 1):
            skill_key = (task_id, repetition, "skill")
            comparator_key = (task_id, repetition, comparator)

            skill_status = slot_status(skill_key)
            comparator_status = slot_status(comparator_key)

            # Pair-level precedence: identity, duplication,
            # infrastructure, then observation validity.
            if (
                "metadata_conflict" in (
                    skill_status, comparator_status
                )
            ):
                exclusions["metadata_conflict"] += 1
                continue

            if "duplicate" in (skill_status, comparator_status):
                exclusions["duplicate_observation"] += 1
                continue

            if "infrastructure" in (
                skill_status, comparator_status
            ):
                exclusions["infrastructure_failure"] += 1
                continue

            if skill_status == "missing" and comparator_status == "missing":
                reason = "both_missing"
            elif skill_status == "invalid" and comparator_status == "invalid":
                reason = "both_invalid"
            elif skill_status == "missing" and comparator_status == "invalid":
                reason = "skill_missing_comparator_invalid"
            elif skill_status == "invalid" and comparator_status == "missing":
                reason = "skill_invalid_comparator_missing"
            elif skill_status == "missing":
                reason = "skill_missing"
            elif comparator_status == "missing":
                reason = "comparator_missing"
            elif skill_status == "invalid":
                reason = "skill_invalid"
            elif comparator_status == "invalid":
                reason = "comparator_invalid"
            else:
                reason = None

            if reason is not None:
                exclusions[reason] += 1
                continue

            difference = (
                observations[skill_key]
                - observations[comparator_key]
            )

            task_differences[task_id].append(difference)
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