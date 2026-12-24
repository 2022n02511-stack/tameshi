import os
import sys
from pathlib import Path

import pytest

WORKSPACE = Path(os.environ["SKILLTEST_WORKSPACE"])
sys.path.insert(0, str(WORKSPACE))

from string_utils import reverse_text, is_palindrome, normalize_text


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("hello", "olleh"),
        ("Python", "nohtyP"),
        ("", ""),
        ("a", "a"),
        ("José", "ésoJ"),
    ],
)
def test_reverse_text(text, expected):
    assert reverse_text(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("racecar", True),
        ("RaceCar", True),
        ("A man a plan a canal Panama", True),
        ("never odd or even", True),
        ("hello", False),
        ("", True),
        ("a", True),
        ("Was it a car or a cat I saw?", False),
    ],
)
def test_is_palindrome(text, expected):
    assert is_palindrome(text) is expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("  Hello  World  ", "hello world"),
        ("PYTHON", "python"),
        ("multiple   spaces", "multiple spaces"),
        ("\tHello\nWorld\t", "hello world"),
        ("", ""),
        ("   ", ""),
        ("José  SMITH", "josé smith"),
    ],
)
def test_normalize_text(text, expected):
    assert normalize_text(text) == expected


@pytest.mark.parametrize("value", [None, 123, True, [], {}])
@pytest.mark.parametrize(
    "function",
    [reverse_text, is_palindrome, normalize_text],
)
def test_non_string_input_raises_type_error(function, value):
    with pytest.raises(TypeError):
        function(value)