
import os
import json

from openai import OpenAI
from skilltest.adapters.base import AgentTask, AgentResult
from skilltest.tools import execute_tool


MAX_TOOL_CALLS = 10


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List files and directories in the assigned workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative directory path. Defaults to workspace root."
                    }
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read the contents of a file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"}
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Create or overwrite a file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": "Replace a unique section of an existing file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "old_text": {"type": "string"},
                    "new_text": {"type": "string"},
                },
                "required": ["path", "old_text", "new_text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_files",
            "description": "Search for text inside files in the workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "path": {
                        "type": "string",
                        "description": "Directory to search. Defaults to workspace root."
                    },
                },
                "required": ["query"],
            },
        },
    },
]

from skilltest.tool_registry import TOOL_DEFINITIONS, execute_registered_tool


def convert_tools_to_groq():
    groq_tools = []

    for tool in TOOL_DEFINITIONS:
        properties = {}
        required = []

        for name, definition in tool["parameters"].items():
            properties[name] = {
                "type": definition["type"],
                "description": definition.get("description", ""),
            }

            if definition["required"]:
                required.append(name)

        groq_tools.append({
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool["description"],
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                },
            },
        })

    return groq_tools

class GroqAdapter:
    def __init__(self, model: str = "openai/gpt-oss-20b"):
        api_key = os.environ.get("GROQ_API_KEY")

        if not api_key:
            raise RuntimeError("GROQ_API_KEY environment variable is not set")

        self.client = OpenAI(
            api_key=api_key,
            base_url="https://api.groq.com/openai/v1",
        )

        self.model = model

    def run(self, task: AgentTask) -> AgentResult:
        try:
            messages = [
                {"role": "user", "content": task.prompt}
            ]

            tool_calls_used = 0

            while tool_calls_used < MAX_TOOL_CALLS:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    tools=TOOLS,
                    tool_choice="auto",
                )

                message = response.choices[0].message

                # The model has finished without requesting another tool.
                if not message.tool_calls:
                    return AgentResult(
                        response=message.content or "",
                        success=True,
                    )

                # Add the assistant's tool-call message to the conversation.
                messages.append({
                    "role": "assistant",
                    "content": message.content,
                    "tool_calls": [
                        {
                            "id": call.id,
                            "type": "function",
                            "function": {
                                "name": call.function.name,
                                "arguments": call.function.arguments,
                            },
                        }
                        for call in message.tool_calls
                    ],
                })

                # Execute each requested tool.
                for tool_call in message.tool_calls:
                    if tool_calls_used >= MAX_TOOL_CALLS:
                        break

                    tool_calls_used += 1

                    tool_name = tool_call.function.name

                    try:
                        arguments = json.loads(
                            tool_call.function.arguments
                        )

                        if not isinstance(arguments, dict):
                            raise ValueError(
                                "Tool arguments must be a JSON object"
                            )

                        tool_result = execute_tool(
                            tool_name,
                            arguments,
                            task.workspace,
                        )

                        result = {
                            "success": True,
                            "result": tool_result,
                        }

                    except Exception as exc:
                        result = {
                            "success": False,
                            "error": str(exc),
                        }

                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(
                            result,
                            ensure_ascii=False,
                            default=str,
                        ),
                    })

            # Tool-call limit reached: ask the model to finish without tools.
            messages.append({
                "role": "user",
                "content": (
                    "You have reached the tool-call limit. "
                    "Do not request more tools. Give your final response "
                    "using the information already available."
                ),
            })

            final_response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
            )

            return AgentResult(
                response=final_response.choices[0].message.content or "",
                success=True,
            )

        except Exception as exc:
            return AgentResult(
                response="",
                success=False,
                error=str(exc),
            )
