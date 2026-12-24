import os
import sys
from pathlib import Path

import pytest

WORKSPACE = Path(os.environ["SKILLTEST_WORKSPACE"])
sys.path.insert(0, str(WORKSPACE))

from greeting import greet


def test_default_greeting():
    assert greet() == "Hello, world!"


def test_named_greeting():
    assert greet("Alice") == "Hello, Alice!"


def test_whitespace_is_stripped():
    assert greet("  Alice  ") == "Hello, Alice!"


def test_empty_name_uses_default():
    assert greet("") == "Hello, world!"


def test_whitespace_only_name_uses_default():
    assert greet("   ") == "Hello, world!"


def test_name_capitalization_is_preserved():
    assert greet("aLiCe") == "Hello, aLiCe!"


def test_unicode_name():
    assert greet("José") == "Hello, José!"


@pytest.mark.parametrize("name", [None, 123, True, [], {}])
def test_non_string_name_raises_type_error(name):
    with pytest.raises(TypeError):
        greet(name)