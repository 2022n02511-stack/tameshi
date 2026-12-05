
import json
import os
from time import perf_counter

from mistralai.client import Mistral
from skilltest.adapters.base import (
    AgentTask,
    AgentResult,
    ToolCallRecord,
)
from skilltest.tool_registry import (
    TOOL_DEFINITIONS,
    execute_registered_tool,
)


VALID_TOOL_NAMES = {
    tool["name"] for tool in TOOL_DEFINITIONS
}


def classify_mistral_error(error):
    message = str(error).lower()
    error_name = type(error).__name__.lower()

    if (
        isinstance(error, TimeoutError)
        or "timeout" in message
        or "timed out" in message
        or "timeout" in error_name
    ):
        return "timeout"

    if "unknown tool" in message or "invalid tool" in message:
        return "invalid_tool_name"

    if "tool call" in message and (
        "parse" in message or "malformed" in message
    ):
        return "malformed_tool_call"

    if (
        type(error).__module__.startswith("mistralai")
        or "connection" in error_name
        or "status" in error_name
    ):
        return "provider_api_error"

    return "agent_error"


def convert_tools_to_mistral():
    mistral_tools = []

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

        mistral_tools.append({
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

    return mistral_tools


def _message_to_dict(message):
    """Convert an SDK message into a conversation dictionary."""
    if hasattr(message, "model_dump"):
        return message.model_dump(exclude_unset=True)

    if isinstance(message, dict):
        return message

    raise TypeError("Unsupported Mistral message format")


class MistralAdapter:
    def __init__(
        self,
        model: str = "mistral-small-latest",
        max_tool_calls: int = 10,
    ):
        if max_tool_calls < 0:
            raise ValueError("max_tool_calls cannot be negative")

        api_key = os.environ.get("MISTRAL_API_KEY")

        if not api_key:
            raise RuntimeError(
                "MISTRAL_API_KEY environment variable is not set"
            )

        self.client = Mistral(api_key=api_key)
        self.model = model
        self.max_tool_calls = max_tool_calls
        self.tools = convert_tools_to_mistral()

    def list_models(self) -> list[str]:
        """Return models available through the Mistral account."""
        response = self.client.models.list()

        return sorted(model.id for model in response.data)

    def run(self, task: AgentTask) -> AgentResult:
        started_at = perf_counter()
        tool_call_records = []

        input_tokens = 0
        output_tokens = 0
        total_tokens = 0
        usage_reported = False

        try:
            messages = [
                {"role": "user", "content": task.prompt}
            ]

            tool_calls_used = 0

            while tool_calls_used < self.max_tool_calls:
                response = self.client.chat.complete(
                    model=self.model,
                    messages=messages,
                    tools=self.tools,
                    tool_choice="auto",
                )

                if response.usage:
                    usage_reported = True
                    input_tokens += response.usage.prompt_tokens or 0
                    output_tokens += response.usage.completion_tokens or 0
                    total_tokens += response.usage.total_tokens or 0

                message = response.choices[0].message

                if not message.tool_calls:
                    return AgentResult(
                        response=message.content or "",
                        success=True,
                        input_tokens=input_tokens if usage_reported else None,
                        output_tokens=output_tokens if usage_reported else None,
                        total_tokens=total_tokens if usage_reported else None,
                        duration_seconds=perf_counter() - started_at,
                        tool_calls=tool_call_records,
                    )

                messages.append(_message_to_dict(message))

                for tool_call in message.tool_calls:
                    tool_name = tool_call.function.name
                    arguments = {}
                    tool_started_at = perf_counter()

                    try:
                        if tool_calls_used >= self.max_tool_calls:
                            raise ValueError(
                                "Tool-call limit reached; call was not executed"
                            )

                        tool_calls_used += 1

                        if tool_name not in VALID_TOOL_NAMES:
                            raise ValueError(
                                f"Unknown tool name: {tool_name}"
                            )

                        raw_arguments = tool_call.function.arguments

                        arguments = (
                            json.loads(raw_arguments)
                            if isinstance(raw_arguments, str)
                            else raw_arguments
                        )

                        if not isinstance(arguments, dict):
                            raise ValueError(
                                "Tool arguments must be a JSON object"
                            )

                        result = execute_registered_tool(
                            tool_name,
                            arguments,
                            task.workspace,
                        )

                        tool_result = {
                            "success": True,
                            "result": result,
                        }

                    except Exception as exc:
                        tool_result = {
                            "success": False,
                            "error": str(exc),
                        }

                    tool_call_records.append(
                        ToolCallRecord(
                            name=tool_name,
                            arguments=arguments,
                            success=tool_result["success"],
                            duration_seconds=perf_counter() - tool_started_at,
                            error=tool_result.get("error"),
                        )
                    )

                    messages.append({
                        "role": "tool",
                        "name": tool_name,
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(
                            tool_result,
                            ensure_ascii=False,
                            default=str,
                        ),
                    })

            # Tool-call limit reached. Request a final answer.
            messages.append({
                "role": "user",
                "content": (
                    "You have reached the tool-call limit. "
                    "Do not request more tools. Give your final response "
                    "using the information already available."
                ),
            })

            final_response = self.client.chat.complete(
                model=self.model,
                messages=messages,
            )

            if final_response.usage:
                usage_reported = True
                input_tokens += final_response.usage.prompt_tokens or 0
                output_tokens += final_response.usage.completion_tokens or 0
                total_tokens += final_response.usage.total_tokens or 0

            return AgentResult(
                response=final_response.choices[0].message.content or "",
                success=True,
                input_tokens=input_tokens if usage_reported else None,
                output_tokens=output_tokens if usage_reported else None,
                total_tokens=total_tokens if usage_reported else None,
                duration_seconds=perf_counter() - started_at,
                tool_calls=tool_call_records,
            )

        except Exception as exc:
            return AgentResult(
                response="",
                success=False,
                error=str(exc),
                failure_category=classify_mistral_error(exc),
                input_tokens=input_tokens if usage_reported else None,
                output_tokens=output_tokens if usage_reported else None,
                total_tokens=total_tokens if usage_reported else None,
                duration_seconds=perf_counter() - started_at,
                tool_calls=tool_call_records,
            )
