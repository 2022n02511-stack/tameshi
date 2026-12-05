
from skilltest.tools import execute_tool


TOOL_DEFINITIONS = [
    {
        "name": "list_files",
        "description": "List files and directories in the assigned workspace.",
        "parameters": {
            "path": {
                "type": "string",
                "description": "Relative directory path. Defaults to workspace root.",
                "required": False,
            }
        },
    },
    {
        "name": "read_file",
        "description": "Read the contents of a file.",
        "parameters": {
            "path": {
                "type": "string",
                "required": True,
            }
        },
    },
    {
        "name": "write_file",
        "description": "Create or overwrite a file.",
        "parameters": {
            "path": {
                "type": "string",
                "required": True,
            },
            "content": {
                "type": "string",
                "required": True,
            },
        },
    },
    {
        "name": "edit_file",
        "description":(
    "Replace a small, unique section of an existing file. "
    "Use only for short targeted edits. Do not send the entire file "
    "as old_text; use write_file for substantial or whole-file changes."
),
        "parameters": {
            "path": {
                "type": "string",
                "required": True,
            },
            "old_text": {
                "type": "string",
                "required": True,
            },
            "new_text": {
                "type": "string",
                "required": True,
            },
        },
    },
    {
        "name": "search_files",
        "description": "Search for text inside workspace files.",
        "parameters": {
            "query": {
                "type": "string",
                "required": True,
            },
            "path": {
                "type": "string",
                "required": False,
            },
        },
    },
]


def execute_registered_tool(
    tool_name: str,
    arguments: dict,
    workspace,
):
    available_tools = {
        tool["name"] for tool in TOOL_DEFINITIONS
    }

    if tool_name not in available_tools:
        raise ValueError(f"Unknown tool: {tool_name}")

    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be a dictionary")

    return execute_tool(tool_name, arguments, workspace)
