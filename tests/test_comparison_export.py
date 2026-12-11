
import csv

from skilltest.comparison_report import export_comparison_csv


def test_export_comparison_csv(tmp_path, monkeypatch):
    comparisons = [
        {
            "provider": "groq",
            "model": "test-model",
            "condition": "baseline",
            "runs": 5,
            "successful": 4,
            "evaluated": 5,
            "success_rate": 0.8,
            "average_duration": 1.5,
            "average_tokens": 500,
        }
    ]

    monkeypatch.setattr(
        "skilltest.comparison_report.build_comparison",
        lambda **kwargs: comparisons,
    )

    output = export_comparison_csv(runs_dir=tmp_path)

    assert output.exists()

    with output.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))

    assert len(rows) == 1
    assert rows[0]["provider"] == "groq"
    assert rows[0]["success_rate"] == "0.8"


def test_export_comparison_csv_custom_path(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "skilltest.comparison_report.build_comparison",
        lambda **kwargs: [],
    )

    output = tmp_path / "custom" / "results.csv"

    result = export_comparison_csv(
        runs_dir=tmp_path,
        output_path=output,
    )

    assert result == output
    assert output.exists()
