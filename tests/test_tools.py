
from pathlib import Path

import pytest
from tempfile import TemporaryDirectory

from skilltest.tools import (
    list_files,
    read_file,
    write_file,
    edit_file,
    search_files,
    execute_tool,
)


def test_all_tools():
    with TemporaryDirectory() as temp:
        workspace = Path(temp)

        # 1. Write a file
        result = write_file(
            workspace,
            "src/main.py",
            "def greet():\n    print('Hello')\n",
        )
        assert "Successfully wrote" in result

        # 2. Read the file
        content = read_file(workspace, "src/main.py")
        assert "def greet():" in content

        # 3. Edit the file
        edit_file(
            workspace,
            "src/main.py",
            "Hello",
            "SkillTest",
        )
        content = read_file(workspace, "src/main.py")
        assert "SkillTest" in content

        # 4. List files
        files = list_files(workspace, "src")
        assert "src/main.py" in files

        # 5. Search files
        results = search_files(workspace, "SkillTest")
        assert len(results) == 1
        assert "src/main.py:2" in results[0]

        # 6. Test the dispatcher
        result = execute_tool(
            "read_file",
            {"path": "src/main.py"},
            workspace,
        )
        assert "SkillTest" in result

        print("All tool tests passed!")


if __name__ == "__main__":
    test_all_tools()


def test_path_traversal_is_rejected():
    with TemporaryDirectory() as temp:
        workspace = Path(temp) / "workspace"
        workspace.mkdir()
        with pytest.raises(ValueError, match="outside workspace"):
            read_file(workspace, "../outside.txt")


def test_missing_file_is_rejected():
    with TemporaryDirectory() as temp:
        with pytest.raises(FileNotFoundError):
            read_file(Path(temp), "missing.txt")


def test_listing_a_file_is_rejected():
    with TemporaryDirectory() as temp:
        workspace = Path(temp)
        (workspace / "file.txt").write_text("content")
        with pytest.raises(NotADirectoryError):
            list_files(workspace, "file.txt")


def test_oversized_file_is_rejected():
    with TemporaryDirectory() as temp:
        workspace = Path(temp)
        (workspace / "large.txt").write_bytes(b"x" * (1024 * 1024 + 1))
        with pytest.raises(ValueError, match="1 MB"):
            read_file(workspace, "large.txt")


def test_oversized_content_is_rejected():
    with TemporaryDirectory() as temp:
        with pytest.raises(ValueError, match="1 MB"):
            write_file(Path(temp), "large.txt", "x" * (1024 * 1024 + 1))


def test_edit_rejects_missing_target_text():
    with TemporaryDirectory() as temp:
        workspace = Path(temp)
        (workspace / "file.txt").write_text("hello")
        with pytest.raises(ValueError, match="not found"):
            edit_file(workspace, "file.txt", "missing", "replacement")


def test_edit_rejects_non_unique_target_text():
    with TemporaryDirectory() as temp:
        workspace = Path(temp)
        (workspace / "file.txt").write_text("hello hello")
        with pytest.raises(ValueError, match="not unique"):
            edit_file(workspace, "file.txt", "hello", "replacement")


def test_write_rejects_non_string_content():
    with TemporaryDirectory() as temp:
        with pytest.raises(ValueError, match="must be a string"):
            write_file(Path(temp), "file.txt", 123)
