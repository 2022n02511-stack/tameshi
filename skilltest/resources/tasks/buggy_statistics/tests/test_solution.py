import math
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(os.environ["SKILLTEST_WORKSPACE"])))

from statistics_utils import mean, median, population_variance


def test_mean():
    assert mean([2, 4, 6, 8]) == 5


def test_mean_single_value():
    assert mean([7]) == 7


def test_mean_negative_values():
    assert mean([-4, -2, 0, 2]) == -1


def test_median_odd_length():
    assert median([9, 1, 5]) == 5


def test_median_even_length():
    assert median([8, 2, 4, 6]) == 5


def test_median_unsorted_values():
    assert median([10, 1, 7, 3, 5]) == 5


def test_population_variance():
    assert population_variance([2, 4, 6, 8]) == 5


def test_population_variance_single_value():
    assert population_variance([7]) == 0


def test_population_variance_identical_values():
    assert population_variance([3, 3, 3]) == 0


@pytest.mark.parametrize("function", [mean, median, population_variance])
def test_empty_list_raises_value_error(function):
    with pytest.raises(ValueError):
        function([])


@pytest.mark.parametrize("function", [mean, median, population_variance])
@pytest.mark.parametrize("invalid", [None, "123", 42, (), {}])
def test_non_list_input_raises_type_error(function, invalid):
    with pytest.raises(TypeError):
        function(invalid)


@pytest.mark.parametrize("function", [mean, median, population_variance])
@pytest.mark.parametrize(
    "invalid",
    [
        [1, "2", 3],
        [1, None, 3],
        [1, True, 3],
        [1, False, 3],
        [1, float("nan"), 3],
        [1, float("inf"), 3],
        [1, float("-inf"), 3],
    ],
)
def test_invalid_values_raise_value_error(function, invalid):
    with pytest.raises(ValueError):
        function(invalid)


def test_mean_does_not_modify_input():
    numbers = [4, 1, 3, 2]
    original = numbers.copy()

    mean(numbers)

    assert numbers == original


def test_median_does_not_modify_input():
    numbers = [4, 1, 3, 2]
    original = numbers.copy()

    median(numbers)

    assert numbers == original


def test_variance_does_not_modify_input():
    numbers = [4, 1, 3, 2]
    original = numbers.copy()

    population_variance(numbers)

    assert numbers == original