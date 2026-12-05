import os
import sys
from pathlib import Path

import pytest


WORKSPACE = Path(os.environ["SKILLTEST_WORKSPACE"])
sys.path.insert(0, str(WORKSPACE))

from calculator import add, subtract, multiply, divide


def test_add():
    assert add(5, 3) == 8
    assert add(-5, 3) == -2
    assert add(2.5, 1.5) == 4.0


def test_subtract():
    assert subtract(5, 3) == 2
    assert subtract(3, 5) == -2
    assert subtract(5.5, 2.5) == 3.0


def test_multiply():
    assert multiply(5, 3) == 15
    assert multiply(-4, 3) == -12
    assert multiply(2.5, 4) == 10.0


def test_divide():
    assert divide(10, 2) == 5
    assert divide(7, 2) == 3.5
    assert divide(-12, 3) == -4


def test_divide_by_zero():
    with pytest.raises(ZeroDivisionError):
        divide(10, 0)
