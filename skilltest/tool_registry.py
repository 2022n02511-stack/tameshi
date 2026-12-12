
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
        "description": (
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


TOOL_PROFILES = {
    "full": {
        tool["name"] for tool in TOOL_DEFINITIONS
    },
    "read_only": {
        "list_files",
        "read_file",
        "search_files",
    },
}


def get_tool_definitions(profile: str = "full") -> list[dict]:
    """Return tool definitions allowed by the requested profile."""
    if not isinstance(profile, str) or profile not in TOOL_PROFILES:
        raise ValueError(f"Unknown tool profile: {profile}")

    allowed_tools = TOOL_PROFILES[profile]

    return [
        tool
        for tool in TOOL_DEFINITIONS
        if tool["name"] in allowed_tools
    ]


def execute_registered_tool(
    tool_name: str,
    arguments: dict,
    workspace,
    tool_profile: str = "full",
):
    """Validate permissions and execute a registered tool."""
    if not isinstance(tool_profile, str):
        raise ValueError(f"Unknown tool profile: {tool_profile}")

    available_tools = TOOL_PROFILES.get(tool_profile)

    if available_tools is None:
        raise ValueError(f"Unknown tool profile: {tool_profile}")

    if tool_name not in available_tools:
        raise ValueError(
            f"Tool '{tool_name}' is not allowed in the "
            f"'{tool_profile}' profile"
        )

    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be a dictionary")

    return execute_tool(tool_name, arguments, workspace)
