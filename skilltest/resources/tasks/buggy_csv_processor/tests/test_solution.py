import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(os.environ["SKILLTEST_WORKSPACE"])))

from csv_processor import read_csv_records


def write_csv(tmp_path, content):
    path = tmp_path / "records.csv"
    path.write_text(content, encoding="utf-8")
    return path


def test_reads_basic_records(tmp_path):
    path = write_csv(tmp_path, "name,age\nAlex,25\nSam,30\n")

    assert read_csv_records(path) == [
        {"name": "Alex", "age": "25"},
        {"name": "Sam", "age": "30"},
    ]


def test_empty_file_returns_empty_list(tmp_path):
    path = write_csv(tmp_path, "")

    assert read_csv_records(path) == []


def test_header_only_returns_empty_list(tmp_path):
    path = write_csv(tmp_path, "name,age\n")

    assert read_csv_records(path) == []


def test_quoted_field_can_contain_comma(tmp_path):
    path = write_csv(
        tmp_path,
        'name,description\nAlex,"Engineer, researcher"\n',
    )

    assert read_csv_records(path) == [
        {"name": "Alex", "description": "Engineer, researcher"}
    ]


def test_quoted_field_can_contain_newline(tmp_path):
    path = write_csv(
        tmp_path,
        'name,description\nAlex,"Line one\nLine two"\n',
    )

    assert read_csv_records(path) == [
        {"name": "Alex", "description": "Line one\nLine two"}
    ]


def test_quoted_field_can_contain_escaped_quotes(tmp_path):
    path = write_csv(
        tmp_path,
        'name,quote\nAlex,"He said ""hello"""\n',
    )

    assert read_csv_records(path) == [
        {"name": "Alex", "quote": 'He said "hello"'}
    ]


def test_skips_blank_rows(tmp_path):
    path = write_csv(tmp_path, "name,age\nAlex,25\n\nSam,30\n")

    assert read_csv_records(path) == [
        {"name": "Alex", "age": "25"},
        {"name": "Sam", "age": "30"},
    ]


@pytest.mark.parametrize(
    "content",
    [
        "name,age\nAlex\n",
        "name,age\nAlex,25,extra\n",
    ],
)
def test_rejects_rows_with_wrong_field_count(tmp_path, content):
    path = write_csv(tmp_path, content)

    with pytest.raises(ValueError):
        read_csv_records(path)


def test_error_identifies_physical_line_number(tmp_path):
    path = write_csv(tmp_path, "name,age\nAlex,25\nSam\n")

    with pytest.raises(ValueError, match="3"):
        read_csv_records(path)


def test_preserves_empty_fields(tmp_path):
    path = write_csv(tmp_path, "name,age\nAlex,\n")

    assert read_csv_records(path) == [
        {"name": "Alex", "age": ""}
    ]


def test_preserves_field_values_as_strings(tmp_path):
    path = write_csv(tmp_path, "name,age,active\nAlex,25,true\n")

    result = read_csv_records(path)[0]

    assert result == {
        "name": "Alex",
        "age": "25",
        "active": "true",
    }
    assert isinstance(result["age"], str)


def test_does_not_modify_input_file(tmp_path):
    content = "name,age\nAlex,25\n"
    path = write_csv(tmp_path, content)

    read_csv_records(path)

    assert path.read_text(encoding="utf-8") == content


def test_missing_file_raises_file_not_found_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        read_csv_records(tmp_path / "missing.csv")