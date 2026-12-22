
from rich.console import Console

from skilltest.report import (
    build_statistical_comparison_section,
)


def render_comparison(comparison):
    console = Console(
        record=True,
        width=140,
        force_terminal=False,
    )

    console.print(
        build_statistical_comparison_section(comparison)
    )

    return console.export_text()


def test_available_comparison_renders_results_and_verdicts():
    comparison = {
        "status": "available",
        "comparisons": {
            "skill_vs_control": {
                "verdict": "helped",
                "effect_pp": 12.5,
                "ci_lower_pp": 4.0,
                "ci_upper_pp": 21.0,
                "contributing_tasks": 20,
                "matched_pairs": 160,
                "scheduled_pairs": 160,
                "excluded_pairs": 0,
                "pair_coverage": 1.0,
                "exclusions_by_reason": {},
                "inference_status": "estimated",
                "per_task": [],
            },
            "skill_vs_baseline": {
                "verdict": "inconclusive",
                "effect_pp": 8.0,
                "ci_lower_pp": -1.0,
                "ci_upper_pp": 17.0,
                "contributing_tasks": 20,
                "matched_pairs": 160,
                "scheduled_pairs": 160,
                "excluded_pairs": 0,
                "pair_coverage": 1.0,
                "exclusions_by_reason": {},
                "inference_status": "estimated",
                "per_task": [],
            },
        },
    }

    output = render_comparison(comparison)

    assert "Skill vs Control" in output
    assert "Skill vs Baseline" in output
    assert "+12.50 pp" in output
    assert "+8.00 pp" in output
    assert "Helped" in output
    assert "Inconclusive" in output
    assert "95% CI" in output


def test_insufficient_tasks_renders_per_task_results():
    comparison = {
        "status": "available",
        "comparisons": {
            "skill_vs_control": {
                "verdict": "inconclusive",
                "effect_pp": 25.0,
                "ci_lower_pp": None,
                "ci_upper_pp": None,
                "contributing_tasks": 2,
                "matched_pairs": 4,
                "scheduled_pairs": 4,
                "excluded_pairs": 0,
                "pair_coverage": 1.0,
                "exclusions_by_reason": {},
                "inference_status": "insufficient_tasks",
                "per_task": [
                    {
                        "task_id": "task-a",
                        "effect_pp": 50.0,
                        "matched_pairs": 2,
                    },
                    {
                        "task_id": "task-b",
                        "effect_pp": 0.0,
                        "matched_pairs": 2,
                    },
                ],
            },
            "skill_vs_baseline": {},
        },
    }

    output = render_comparison(comparison)

    assert "inferential CI unavailable" in output
    assert "task-a" in output
    assert "task-b" in output
    assert "+50.00 pp" in output
    assert "25.00 pp" in output or "+25.00 pp" in output


def test_unavailable_comparison_renders_reason():
    comparison = {
        "status": "unavailable",
        "unavailable_reason": "Missing schedule metadata.",
        "comparisons": {},
    }

    output = render_comparison(comparison)

    assert "Unavailable" in output
    assert "Missing schedule metadata." in output


def test_non_dictionary_comparison_renders_fallback():
    output = render_comparison(None)

    assert "Statistical comparison unavailable." in output


def test_exclusions_and_coverage_are_rendered():
    comparison = {
        "status": "available",
        "comparisons": {
            "skill_vs_control": {
                "verdict": "inconclusive",
                "effect_pp": 5.0,
                "ci_lower_pp": -2.0,
                "ci_upper_pp": 12.0,
                "contributing_tasks": 10,
                "matched_pairs": 18,
                "scheduled_pairs": 20,
                "excluded_pairs": 2,
                "pair_coverage": 0.9,
                "exclusions_by_reason": {
                    "comparator_invalid": 1,
                    "infrastructure_failure": 1,
                },
                "inference_status": "estimated",
                "per_task": [],
            },
            "skill_vs_baseline": {},
        },
    }

    output = render_comparison(comparison)

    assert "90.0%" in output
    assert "18 matched" in output
    assert "20 scheduled" in output
    assert "comparator_invalid: 1" in output
    assert "infrastructure_failure: 1" in output
