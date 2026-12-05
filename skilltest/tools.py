
from pathlib import Path


MAX_FILE_SIZE = 1_000_000


def resolve_path(workspace: Path, relative_path: str) -> Path:
    if not isinstance(relative_path, str) or not relative_path:
        raise ValueError("Path must be a non-empty string")

    root = Path(workspace).resolve()
    target = (root / relative_path).resolve()

    if not target.is_relative_to(root):
        raise ValueError("Access outside workspace is not allowed")

    return target


def list_files(workspace: Path, relative_path: str = ".") -> list[str]:
    target = resolve_path(workspace, relative_path)
    root = workspace.resolve()

    if not target.is_dir():
        raise NotADirectoryError(relative_path)

    return [
        str(path.relative_to(root))
        for path in sorted(target.iterdir())
    ]


def read_file(workspace: Path, relative_path: str) -> str:
    target = resolve_path(workspace, relative_path)

    if not target.is_file():
        raise FileNotFoundError(relative_path)

    if target.stat().st_size > MAX_FILE_SIZE:
        raise ValueError("File exceeds 1 MB limit")

    return target.read_text(encoding="utf-8")


def write_file(
    workspace: Path,
    relative_path: str,
    content: str,
) -> str:

    if not isinstance(content, str):
        raise ValueError("File content must be a string")
    
    target = resolve_path(workspace, relative_path)

    if target.exists() and not target.is_file():
        raise IsADirectoryError(relative_path)

    if len(content.encode("utf-8")) > MAX_FILE_SIZE:
        raise ValueError("Content exceeds 1 MB limit")

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")

    return f"Successfully wrote {relative_path}"


def edit_file(
    workspace: Path,
    relative_path: str,
    old_text: str,
    new_text: str,
) -> str:


    if not isinstance(old_text, str) or not old_text:
        raise ValueError("old_text must be a non-empty string")

    if not isinstance(new_text, str):
        raise ValueError("new_text must be a string")
    
    content = read_file(workspace, relative_path)

    occurrences = content.count(old_text)

    if occurrences == 0:
        raise ValueError("Target text was not found")

    if occurrences > 1:
        raise ValueError(
            "Target text is not unique; provide more surrounding context"
        )

    updated = content.replace(old_text, new_text, 1)

    return write_file(workspace, relative_path, updated)


def search_files(
    workspace: Path,
    query: str,
    relative_path: str = ".",
    max_results: int = 50,
) -> list[str]:
    target = resolve_path(workspace, relative_path)
    root = workspace.resolve()

    if not target.is_dir():
        raise NotADirectoryError(relative_path)

    if not query:
        raise ValueError("Search query cannot be empty")


    if not isinstance(max_results, int) or isinstance(max_results, bool):
        raise ValueError("max_results must be an integer")

    if max_results < 1:
        raise ValueError("max_results must be at least 1")

    results = []

    try:
        paths = sorted(target.rglob("*"))
    except OSError:
        raise

    for path in paths:
        if not path.is_file():
            continue

        # Skip hidden directories and files, including .git
        if any(part.startswith(".") for part in path.relative_to(root).parts):
            continue

        try:
            if path.stat().st_size > MAX_FILE_SIZE:
                continue

            content = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue

        for line_number, line in enumerate(content.splitlines(), 1):
            if query in line:
                results.append(
                    f"{path.relative_to(root)}:{line_number}: {line.strip()}"
                )

                if len(results) >= max_results:
                    return results

    return results


def execute_tool(
    tool_name: str,
    arguments: dict,
    workspace: Path,
):
    if tool_name == "list_files":
        return list_files(workspace, arguments.get("path", "."))

    if tool_name == "read_file":
        return read_file(workspace, arguments["path"])

    if tool_name == "write_file":
        return write_file(
            workspace,
            arguments["path"],
            arguments["content"],
        )

    if tool_name == "edit_file":
        return edit_file(
            workspace,
            arguments["path"],
            arguments["old_text"],
            arguments["new_text"],
        )

    if tool_name == "search_files":
        return search_files(
            workspace,
            arguments["query"],
            arguments.get("path", "."),
        )

    raise ValueError(f"Unknown tool: {tool_name}")
