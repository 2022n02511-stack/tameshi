import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(os.environ["SKILLTEST_WORKSPACE"])))

from config_loader import load_config


def test_returns_defaults_when_no_overrides_exist():
    defaults = {"name": "Tameshi", "workers": 2}

    assert load_config(defaults, {}) == defaults


def test_environment_overrides_string():
    result = load_config(
        {"name": "default"},
        {"APP_NAME": "production"},
    )

    assert result["name"] == "production"


def test_environment_overrides_integer():
    result = load_config(
        {"workers": 2},
        {"APP_WORKERS": "5"},
    )

    assert result["workers"] == 5
    assert isinstance(result["workers"], int)


def test_environment_overrides_float():
    result = load_config(
        {"rate": 0.5},
        {"APP_RATE": "1.25"},
    )

    assert result["rate"] == 1.25
    assert isinstance(result["rate"], float)


@pytest.mark.parametrize("value", ["true", "TRUE", "1", "yes", "On"])
def test_boolean_true_values(value):
    assert load_config(
        {"enabled": False},
        {"APP_ENABLED": value},
    )["enabled"] is True


@pytest.mark.parametrize("value", ["false", "FALSE", "0", "no", "Off"])
def test_boolean_false_values(value):
    assert load_config(
        {"enabled": True},
        {"APP_ENABLED": value},
    )["enabled"] is False


@pytest.mark.parametrize("value", ["maybe", "", "2", "enabled"])
def test_invalid_boolean_raises_value_error(value):
    with pytest.raises(ValueError):
        load_config({"enabled": True}, {"APP_ENABLED": value})


@pytest.mark.parametrize("value", ["many", "2.5", ""])
def test_invalid_integer_raises_value_error(value):
    with pytest.raises(ValueError):
        load_config({"workers": 2}, {"APP_WORKERS": value})


def test_unknown_environment_variables_are_ignored():
    result = load_config(
        {"name": "default"},
        {"APP_UNKNOWN": "value", "OTHER_NAME": "ignored"},
    )

    assert result == {"name": "default"}


def test_environment_lookup_is_case_insensitive_for_key_name():
    result = load_config(
        {"max_retries": 3},
        {"APP_MAX_RETRIES": "7"},
    )

    assert result["max_retries"] == 7


def test_does_not_modify_defaults():
    defaults = {"name": "default", "workers": 2}
    original = defaults.copy()

    load_config(defaults, {"APP_NAME": "changed"})

    assert defaults == original


def test_returns_a_new_dictionary():
    defaults = {"name": "default"}

    result = load_config(defaults, {})

    assert result is not defaults


@pytest.mark.parametrize("invalid", [None, "text", [], 42])
def test_rejects_invalid_defaults(invalid):
    with pytest.raises(TypeError):
        load_config(invalid, {})


@pytest.mark.parametrize("invalid", ["text", [], 42])
def test_rejects_invalid_environment_argument(invalid):
    with pytest.raises(TypeError):
        load_config({}, invalid)