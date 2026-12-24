import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(os.environ["SKILLTEST_WORKSPACE"])))

from dictionary_utils import get_nested, merge_dicts


def test_get_nested_value():
    data = {"user": {"profile": {"name": "Alex"}}}
    assert get_nested(data, ["user", "profile", "name"]) == "Alex"


def test_get_nested_top_level_value():
    assert get_nested({"name": "Alex"}, ["name"]) == "Alex"


def test_get_nested_missing_key_returns_default():
    data = {"user": {"name": "Alex"}}
    assert get_nested(data, ["user", "age"], 18) == 18


def test_get_nested_missing_intermediate_dictionary():
    assert get_nested({"user": None}, ["user", "name"], "unknown") == "unknown"


def test_get_nested_empty_keys_returns_original_data():
    data = {"name": "Alex"}
    assert get_nested(data, []) == data


def test_get_nested_does_not_modify_input():
    data = {"user": {"name": "Alex"}}
    original = {"user": {"name": "Alex"}}

    get_nested(data, ["user", "name"])

    assert data == original


def test_merge_dicts_combines_entries():
    assert merge_dicts({"a": 1}, {"b": 2}) == {"a": 1, "b": 2}


def test_merge_dicts_second_dictionary_takes_precedence():
    assert merge_dicts({"a": 1, "b": 2}, {"b": 3}) == {
        "a": 1,
        "b": 3,
    }


def test_merge_dicts_does_not_modify_first_input():
    first = {"a": 1}
    original = {"a": 1}

    merge_dicts(first, {"b": 2})

    assert first == original


def test_merge_dicts_does_not_modify_second_input():
    second = {"b": 2}
    original = {"b": 2}

    merge_dicts({"a": 1}, second)

    assert second == original


def test_merge_dicts_returns_new_dictionary():
    first = {"a": 1}
    result = merge_dicts(first, {"b": 2})

    assert result is not first


@pytest.mark.parametrize("invalid", [None, "text", 42, [], ()])
def test_get_nested_rejects_non_dictionary_data(invalid):
    with pytest.raises(TypeError):
        get_nested(invalid, ["key"])


@pytest.mark.parametrize("invalid", [None, "key", 42])
def test_get_nested_rejects_invalid_keys_argument(invalid):
    with pytest.raises(TypeError):
        get_nested({}, invalid)


@pytest.mark.parametrize(
    "first, second",
    [
        (None, {}),
        ({}, None),
        ("text", {}),
        ({}, "text"),
        ([], {}),
        ({}, []),
    ],
)
def test_merge_dicts_rejects_non_dictionary_arguments(first, second):
    with pytest.raises(TypeError):
        merge_dicts(first, second)