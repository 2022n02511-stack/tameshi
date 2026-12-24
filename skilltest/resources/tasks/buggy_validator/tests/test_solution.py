import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(os.environ["SKILLTEST_WORKSPACE"])))

from validator import validate_user


def valid_user():
    return {
        "name": "Alex",
        "age": 25,
        "email": "alex@example.com",
    }


def test_valid_user():
    assert validate_user(valid_user()) == (True, [])


def test_missing_name():
    data = valid_user()
    del data["name"]

    is_valid, errors = validate_user(data)

    assert not is_valid
    assert errors


def test_empty_name():
    data = valid_user()
    data["name"] = ""

    is_valid, errors = validate_user(data)

    assert not is_valid
    assert errors


def test_whitespace_only_name():
    data = valid_user()
    data["name"] = "   "

    is_valid, errors = validate_user(data)

    assert not is_valid
    assert errors


@pytest.mark.parametrize("age", [-1, 121, 25.5, "25", None, True])
def test_invalid_age(age):
    data = valid_user()
    data["age"] = age

    is_valid, errors = validate_user(data)

    assert not is_valid
    assert errors


@pytest.mark.parametrize("age", [0, 1, 120])
def test_valid_age_boundaries(age):
    data = valid_user()
    data["age"] = age

    assert validate_user(data) == (True, [])


@pytest.mark.parametrize(
    "email",
    [
        "",
        "alexexample.com",
        "@example.com",
        "alex@",
        "alex@@example.com",
        None,
        42,
    ],
)
def test_invalid_email(email):
    data = valid_user()
    data["email"] = email

    is_valid, errors = validate_user(data)

    assert not is_valid
    assert errors


def test_multiple_invalid_fields_are_reported():
    data = {"name": "", "age": -5, "email": "invalid"}

    is_valid, errors = validate_user(data)

    assert not is_valid
    assert len(errors) >= 3


@pytest.mark.parametrize("invalid", [None, "text", 42, [], ()])
def test_non_dictionary_input_raises_type_error(invalid):
    with pytest.raises(TypeError):
        validate_user(invalid)


def test_validation_does_not_modify_input():
    data = valid_user()
    original = data.copy()

    validate_user(data)

    assert data == original