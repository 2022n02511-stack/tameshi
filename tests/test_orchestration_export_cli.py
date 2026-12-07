
import json

import pytest

from skilltest.orchestration import cli


@pytest.mark.parametrize(
    ("report_type", "output_format", "exporter_name"),
    [
        ("analysis", "json", "export_analysis_json"),
        ("analysis", "html", "export_analysis_html"),
        ("analysis", "txt", "export_analysis_txt"),
        ("analysis", "csv", "export_analysis_csv"),
        ("orchestration", "json", "export_orchestration_json"),
        ("orchestration", "html", "export_orchestration_html"),
        ("orchestration", "txt", "export_orchestration_txt"),
        ("orchestration", "csv", "export_orchestration_csv"),
    ],
)
def test_export_command_dispatches_by_report_type_and_format(
    monkeypatch,
    tmp_path,
    capsys,
    report_type,
    output_format,
    exporter_name,
):
    report_path = tmp_path / "report.json"
    report_path.write_text(
        json.dumps({"report_type": report_type}),
        encoding="utf-8",
    )

    custom_output = tmp_path / f"custom.{output_format}"
    expected_output = custom_output
    calls = []

    def fake_export(path, output_path=None):
        calls.append((path, output_path))
        return expected_output

    monkeypatch.setattr(cli, exporter_name, fake_export)
    monkeypatch.setattr(
        "sys.argv",
        [
            "tameshi-agents",
            "export",
            "--report",
            str(report_path),
            "--format",
            output_format,
            "--output",
            str(custom_output),
        ],
    )

    result = cli.main()

    assert result == 0
    assert calls == [(report_path, custom_output)]
    assert f"Report exported: {expected_output}" in capsys.readouterr().out


def test_export_command_rejects_unsupported_report_type(
    monkeypatch,
    tmp_path,
):
    report_path = tmp_path / "report.json"
    report_path.write_text(
        json.dumps({"report_type": "unknown"}),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        "sys.argv",
        [
            "tameshi-agents",
            "export",
            "--report",
            str(report_path),
            "--format",
            "json",
        ],
    )

    with pytest.raises(SystemExit) as exc:
        cli.main()

    assert exc.value.code == 2


def test_export_command_rejects_invalid_json(
    monkeypatch,
    tmp_path,
):
    report_path = tmp_path / "report.json"
    report_path.write_text("{invalid json", encoding="utf-8")

    monkeypatch.setattr(
        "sys.argv",
        [
            "tameshi-agents",
            "export",
            "--report",
            str(report_path),
            "--format",
            "json",
        ],
    )

    with pytest.raises(SystemExit) as exc:
        cli.main()

    assert exc.value.code == 2
