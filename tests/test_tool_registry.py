
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from skilltest.tool_registry import (
    TOOL_DEFINITIONS,
    execute_registered_tool,
    get_tool_definitions,
)


def test_registry():
    with TemporaryDirectory() as temp:
        workspace = Path(temp)

        result = execute_registered_tool(
            "write_file",
            {
                "path": "hello.py",
                "content": 'print("Hello")',
            },
            workspace,
        )

        assert "Successfully wrote" in result

        content = execute_registered_tool(
            "read_file",
            {"path": "hello.py"},
            workspace,
        )

        assert 'print("Hello")' in content

        names = {tool["name"] for tool in TOOL_DEFINITIONS}

        assert names == {
            "list_files",
            "read_file",
            "write_file",
            "edit_file",
            "search_files",
        }


def test_read_only_profile_exposes_only_read_tools():
    tools = get_tool_definitions("read_only")

    names = {tool["name"] for tool in tools}

    assert names == {
        "list_files",
        "read_file",
        "search_files",
    }


@pytest.mark.parametrize("tool_name", ["write_file", "edit_file"])
def test_read_only_profile_rejects_write_tools(tool_name):
    with TemporaryDirectory() as temp:
        workspace = Path(temp)

        with pytest.raises(ValueError, match="not allowed"):
            execute_registered_tool(
                tool_name,
                {},
                workspace,
                tool_profile="read_only",
            )


def test_read_only_profile_can_read_files():
    with TemporaryDirectory() as temp:
        workspace = Path(temp)
        (workspace / "hello.py").write_text(
            'print("Hello")',
            encoding="utf-8",
        )

        content = execute_registered_tool(
            "read_file",
            {"path": "hello.py"},
            workspace,
            tool_profile="read_only",
        )

        assert 'print("Hello")' in content


def test_unknown_tool_profile_is_rejected():
    with TemporaryDirectory() as temp:
        with pytest.raises(ValueError, match="Unknown tool profile"):
            execute_registered_tool(
                "read_file",
                {"path": "hello.py"},
                Path(temp),
                tool_profile="invalid",
            )


if __name__ == "__main__":
    test_registry()


def test_registry_rejects_non_dictionary_arguments():
    with TemporaryDirectory() as temp:
        with pytest.raises(ValueError, match="dictionary"):
            execute_registered_tool("read_file", ["file.txt"], Path(temp))


def test_registry_rejects_unknown_tool():
    with TemporaryDirectory() as temp:
        with pytest.raises(ValueError, match="not allowed"):
            execute_registered_tool("unknown_tool", {}, Path(temp))


def test_registry_rejects_unknown_profile():
    with pytest.raises(ValueError, match="Unknown tool profile"):
        get_tool_definitions("invalid")

@pytest.mark.parametrize("profile", [None, 123, [], {}, True])
def test_get_tool_definitions_rejects_non_string_profile(profile):
    with pytest.raises(ValueError, match="Unknown tool profile"):
        get_tool_definitions(profile)


@pytest.mark.parametrize("profile", [None, 123, [], {}, True])
def test_execute_registered_tool_rejects_non_string_profile(profile):
    with TemporaryDirectory() as temp:
        with pytest.raises(ValueError, match="Unknown tool profile"):
            execute_registered_tool(
                "read_file",
                {"path": "hello.py"},
                Path(temp),
                tool_profile=profile,
            )