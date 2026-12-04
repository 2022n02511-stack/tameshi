from pathlib import Path


def list_files(workspace: Path, relative_path: str = ".") -> list[str]:
    root = workspace.resolve()
    target = (root / relative_path).resolve()

    # Prevent access outside the assigned workspace
    if not target.is_relative_to(root):
        raise ValueError("Access outside workspace is not allowed")

    if not target.is_dir():
        raise NotADirectoryError(relative_path)

    return [
        str(path.relative_to(root))
        for path in sorted(target.iterdir())
    ]

def execute_tool(
    tool_name: str,
    arguments: dict,
    workspace: Path,
):
    if tool_name == "list_files":
        return list_files(
            workspace,
            arguments.get("path", "."),
        )

    raise ValueError(f"Unknown tool: {tool_name}")    