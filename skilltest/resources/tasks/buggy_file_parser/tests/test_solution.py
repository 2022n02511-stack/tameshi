import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(os.environ["SKILLTEST_WORKSPACE"])))

from file_parser import parse_config


def write_config(tmp_path, content):
    path = tmp_path / "config.txt"
    path.write_text(content, encoding="utf-8")
    return path


def test_parse_basic_entries(tmp_path):
    path = write_config(tmp_path, "name=Alex\nage=25\n")

    assert parse_config(path) == {"name": "Alex", "age": "25"}


def test_ignores_blank_lines(tmp_path):
    path = write_config(tmp_path, "\nname=Alex\n\nage=25\n")

    assert parse_config(path) == {"name": "Alex", "age": "25"}


def test_ignores_comments(tmp_path):
    path = write_config(
        tmp_path,
        "# configuration\nname=Alex\n   # another comment\nage=25\n",
    )

    assert parse_config(path) == {"name": "Alex", "age": "25"}


def test_trims_whitespace(tmp_path):
    path = write_config(tmp_path, "  name  =  Alex  \n")

    assert parse_config(path) == {"name": "Alex"}


def test_value_can_contain_equals_signs(tmp_path):
    path = write_config(tmp_path, "url=https://example.com?a=1&b=2\n")

    assert parse_config(path) == {
        "url": "https://example.com?a=1&b=2"
    }


def test_empty_value_is_allowed(tmp_path):
    path = write_config(tmp_path, "description=\n")

    assert parse_config(path) == {"description": ""}


def test_duplicate_keys_use_last_value(tmp_path):
    path = write_config(tmp_path, "mode=basic\nmode=advanced\n")

    assert parse_config(path) == {"mode": "advanced"}


@pytest.mark.parametrize(
    "content",
    [
        "invalid line\n",
        "name=Alex\ninvalid line\n",
        "=value\n",
        "name=Alex\n   =value\n",
    ],
)
def test_malformed_line_raises_value_error(tmp_path, content):
    path = write_config(tmp_path, content)

    with pytest.raises(ValueError):
        parse_config(path)


def test_error_identifies_malformed_line_number(tmp_path):
    path = write_config(tmp_path, "name=Alex\nage=25\ninvalid\n")

    with pytest.raises(ValueError, match="3"):
        parse_config(path)


def test_missing_file_raises_file_not_found_error(tmp_path):
    path = tmp_path / "missing.txt"

    with pytest.raises(FileNotFoundError):
        parse_config(path)


def test_reads_utf8_content(tmp_path):
    path = write_config(tmp_path, "greeting=こんにちは\n")

    assert parse_config(path) == {"greeting": "こんにちは"}


def test_does_not_modify_file(tmp_path):
    content = "name=Alex\nage=25\n"
    path = write_config(tmp_path, content)

    parse_config(path)

    assert path.read_text(encoding="utf-8") == content