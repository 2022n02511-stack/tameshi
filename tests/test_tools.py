
from pathlib import Path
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
