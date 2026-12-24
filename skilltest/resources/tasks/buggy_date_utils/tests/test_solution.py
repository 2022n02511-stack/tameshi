import os
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(os.environ["SKILLTEST_WORKSPACE"])))

from date_utils import add_days, days_between, parse_date


@pytest.mark.parametrize(
    "value, expected",
    [
        ("2026-12-24", date(2026, 12, 24)),
        ("2000-02-29", date(2000, 2, 29)),
        ("2024-01-01", date(2024, 1, 1)),
    ],
)
def test_parse_valid_dates(value, expected):
    assert parse_date(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "2023-02-29",
        "2026-13-01",
        "2026-00-10",
        "2026-04-31",
        "26-01-01",
        "2026-1-01",
        "2026/01/01",
        " 2026-01-01",
        "2026-01-01 ",
        "",
    ],
)
def test_parse_invalid_dates(value):
    with pytest.raises(ValueError):
        parse_date(value)


@pytest.mark.parametrize("value", [None, 42, date(2026, 1, 1), []])
def test_parse_rejects_non_string(value):
    with pytest.raises(TypeError):
        parse_date(value)


def test_days_between_forward():
    assert days_between(date(2026, 1, 1), date(2026, 1, 10)) == 9


def test_days_between_reverse_is_absolute():
    assert days_between(date(2026, 1, 10), date(2026, 1, 1)) == 9


def test_days_between_across_leap_day():
    assert days_between(date(2024, 2, 28), date(2024, 3, 1)) == 2


@pytest.mark.parametrize("start, end", [(None, date(2026, 1, 1)), (date(2026, 1, 1), "2026-01-02")])
def test_days_between_rejects_non_dates(start, end):
    with pytest.raises(TypeError):
        days_between(start, end)


def test_add_days_forward():
    assert add_days(date(2026, 1, 1), 5) == date(2026, 1, 6)


def test_add_days_backward():
    assert add_days(date(2026, 1, 6), -5) == date(2026, 1, 1)


def test_add_days_across_year_boundary():
    assert add_days(date(2025, 12, 31), 1) == date(2026, 1, 1)


def test_add_days_across_leap_day():
    assert add_days(date(2024, 2, 28), 1) == date(2024, 2, 29)


@pytest.mark.parametrize("days", [1.5, "2", None, True, False])
def test_add_days_rejects_invalid_day_count(days):
    with pytest.raises(TypeError):
        add_days(date(2026, 1, 1), days)


@pytest.mark.parametrize("value", [None, "2026-01-01", 42])
def test_add_days_rejects_non_date(value):
    with pytest.raises(TypeError):
        add_days(value, 1)