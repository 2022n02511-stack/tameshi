
from pathlib import Path
from tempfile import TemporaryDirectory

from skilltest.tool_registry import (
    TOOL_DEFINITIONS,
    execute_registered_tool,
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

        print("Tool registry tests passed!")


if __name__ == "__main__":
    test_registry()
