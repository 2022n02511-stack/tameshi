import os
import sys
from pathlib import Path

import pytest

WORKSPACE = Path(os.environ["SKILLTEST_WORKSPACE"])
sys.path.insert(0, str(WORKSPACE))

from list_operations import filter_even, remove_duplicates, sort_numbers


def test_filter_even():
    assert filter_even([1, 2, 3, 4, 6]) == [2, 4, 6]
    assert filter_even([-2, -1, 0, 1, 3]) == [-2, 0]
    assert filter_even([]) == []


def test_filter_even_excludes_booleans_and_non_integers():
    assert filter_even([True, False, 2, 2.0, "4", 5, 6]) == [2, 6]


def test_filter_even_preserves_input():
    values = [1, 2, 3, 4]
    original = values.copy()
    filter_even(values)
    assert values == original


def test_remove_duplicates_preserves_order():
    assert remove_duplicates([3, 1, 3, 2, 1]) == [3, 1, 2]


def test_remove_duplicates_empty():
    assert remove_duplicates([]) == []


def test_remove_duplicates_supports_strings():
    assert remove_duplicates(["a", "b", "a", "c"]) == ["a", "b", "c"]


def test_sort_numbers():
    assert sort_numbers([3, -1, 2, 0]) == [-1, 0, 2, 3]


def test_sort_numbers_empty():
    assert sort_numbers([]) == []


def test_sort_numbers_does_not_modify_input():
    values = [3, 1, 2]
    original = values.copy()
    result = sort_numbers(values)
    assert values == original
    assert result == [1, 2, 3]
    assert result is not values


@pytest.mark.parametrize(
    "function",
    [filter_even, remove_duplicates, sort_numbers],
)
@pytest.mark.parametrize("value", [None, "123", 123, {}, ()])
def test_non_list_input_raises_type_error(function, value):
    with pytest.raises(TypeError):
        function(value)