
import json
import os
from time import perf_counter
from skilltest.adapters.rate_limit import (
    RequestRateLimiter,
    get_provider_rate_limiter,
)
import anthropic

from skilltest.adapters.base import (
    AgentTask,
    AgentResult,
    ToolCallRecord,
)
from skilltest.tool_registry import (
    TOOL_DEFINITIONS,
    execute_registered_tool,
    get_tool_definitions,
)
from skilltest.adapters.retry import retry_api_call
from skilltest.adapters.errors import (
    classify_common_error,
    safe_error_message,
    safe_tool_error_message,
)


def classify_claude_error(error):
    if isinstance(error, (TimeoutError, anthropic.APITimeoutError)):
        return "timeout"
    if isinstance(error, anthropic.RateLimitError):
        return "rate_limit"
    if isinstance(error, anthropic.APIConnectionError):
        return "connection_error"
    if isinstance(error, anthropic.APIStatusError):
        if error.status_code in (401, 403):
            return "authentication_error"
        if error.status_code == 429:
            return "rate_limit"
        if error.status_code >= 500:
            return "server_error"
        return "provider_api_error"
    return classify_common_error(error)

def convert_tools_to_claude(tool_definitions=None):
    if tool_definitions is None:
        tool_definitions = TOOL_DEFINITIONS

    claude_tools = []

    for tool in tool_definitions:
        properties = {}
        required = []

        for name, definition in tool["parameters"].items():
            properties[name] = {
                "type": definition["type"],
                "description": definition.get("description", ""),
            }

            if definition["required"]:
                required.append(name)

        claude_tools.append({
            "name": tool["name"],
            "description": tool["description"],
            "input_schema": {
                "type": "object",
                "properties": properties,
                "required": required,
            },
        })

    return claude_tools


class ClaudeAdapter:
    def __init__(
        self,
        model: str = "claude-sonnet-4-5",
        max_tool_calls: int = 10,
        tool_profile: str = "full",
        rate_limiter: RequestRateLimiter | None = None,
    ):
        if (
            isinstance(max_tool_calls, bool)
            or not isinstance(max_tool_calls, int)
            or max_tool_calls < 0
        ):
            raise ValueError("max_tool_calls must be a non-negative integer")

        api_key = os.environ.get("ANTHROPIC_API_KEY")

        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY environment variable is not set"
            )

        self.client = anthropic.Anthropic(
            api_key=api_key,
            max_retries=0,
        )
        self.model = model
        self.rate_limiter = (
            rate_limiter
            if rate_limiter is not None
            else get_provider_rate_limiter("claude")
        )
        self.max_tool_calls = max_tool_calls
        self.tool_profile = tool_profile
        self.tool_definitions = get_tool_definitions(tool_profile)
        self.valid_tool_names = {
            tool["name"] for tool in self.tool_definitions
        }
        self.tools = convert_tools_to_claude(self.tool_definitions)

    def _create_message(self, **kwargs):
        self.rate_limiter.wait()
        return self.client.messages.create(**kwargs)

    def list_models(self) -> list[str]:
        """Return models available through this Anthropic account."""
        response = self.client.models.list()

        return sorted(model.id for model in response.data)

    def run(self, task: AgentTask) -> AgentResult:
        started_at = perf_counter()
        tool_call_records = []

        input_tokens = 0
        output_tokens = 0
        usage_reported = False

        try:
            messages = [
                {"role": "user", "content": task.prompt}
            ]

            tool_calls_used = 0

            while tool_calls_used < self.max_tool_calls:
                response = retry_api_call(
                    lambda: self._create_message(
                        model=self.model,
                        max_tokens=8192,
                        messages=messages,
                        tools=self.tools,
                    ),
                    should_retry=lambda error: classify_claude_error(error) in {
                        "rate_limit",
                        "server_error",
                        "connection_error",
                        "timeout",
                    },
                )

                if response.usage:
                    usage_reported = True
                    input_tokens += response.usage.input_tokens or 0
                    output_tokens += response.usage.output_tokens or 0

                tool_uses = [
                    block
                    for block in response.content
                    if block.type == "tool_use"
                ]

                if not tool_uses:
                    final_text = "\n".join(
                        block.text
                        for block in response.content
                        if block.type == "text"
                    )

                    return AgentResult(
                        response=final_text,
                        success=bool(final_text.strip()),
                        error=(
                            None if final_text.strip()
                            else safe_error_message("empty_response")
                        ),
                        failure_category=(
                            None if final_text.strip() else "empty_response"
                        ),
                        input_tokens=input_tokens if usage_reported else None,
                        output_tokens=output_tokens if usage_reported else None,
                        total_tokens=(
                            input_tokens + output_tokens
                            if usage_reported else None
                        ),
                        duration_seconds=perf_counter() - started_at,
                        tool_calls=tool_call_records,
                    )

                messages.append({
                    "role": "assistant",
                    "content": response.content,
                })

                tool_results = []

                for tool_use in tool_uses:
                    tool_name = tool_use.name
                    arguments = {}
                    tool_started_at = perf_counter()

                    try:
                        if tool_calls_used >= self.max_tool_calls:
                            raise ValueError(
                                "Tool-call limit reached; call was not executed"
                            )

                        tool_calls_used += 1

                        if tool_name not in self.valid_tool_names:
                            raise ValueError(
                                f"Unknown tool name: {tool_name}"
                            )

                        arguments = tool_use.input

                        if not isinstance(arguments, dict):
                            raise ValueError(
                                "Tool arguments must be a JSON object"
                            )

                        result = execute_registered_tool(
                            tool_name,
                            arguments,
                            task.workspace,
                            tool_profile=self.tool_profile,
                        )

                        tool_result = {
                            "success": True,
                            "result": result,
                        }

                    except Exception as exc:
                        tool_result = {
                            "success": False,
                            "error": safe_tool_error_message(exc),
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

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": tool_use.id,
                        "content": json.dumps(
                            tool_result,
                            ensure_ascii=False,
                            default=str,
                        ),
                    })

                messages.append({
                    "role": "user",
                    "content": tool_results,
                })

            # Tool-call limit reached. Ask Claude to finish without tools.
            messages.append({
                "role": "user",
                "content": (
                    "You have reached the tool-call limit. "
                    "Do not request more tools. Give your final response "
                    "using the information already available."
                ),
            })

            final_response = retry_api_call(
                lambda: self._create_message(
                    model=self.model,
                    max_tokens=8192,
                    messages=messages,
                ),
                should_retry=lambda error: classify_claude_error(error) in {
                    "rate_limit",
                    "server_error",
                    "connection_error",
                    "timeout",
                },
            )

            if final_response.usage:
                usage_reported = True
                input_tokens += final_response.usage.input_tokens or 0
                output_tokens += final_response.usage.output_tokens or 0

            final_text = "\n".join(
                block.text
                for block in final_response.content
                if block.type == "text"
            )

            return AgentResult(
                response=final_text,
                success=bool(final_text.strip()),
                error=(
                    None if final_text.strip()
                    else safe_error_message("empty_response")
                ),
                failure_category=(
                    None if final_text.strip() else "empty_response"
                ),
                input_tokens=input_tokens if usage_reported else None,
                output_tokens=output_tokens if usage_reported else None,
                total_tokens=(
                    input_tokens + output_tokens
                    if usage_reported else None
                ),
                duration_seconds=perf_counter() - started_at,
                tool_calls=tool_call_records,
            )

        except Exception as exc:
            return AgentResult(
                response="",
                success=False,
                error=safe_error_message(classify_claude_error(exc)),
                failure_category=classify_claude_error(exc),
                input_tokens=input_tokens if usage_reported else None,
                output_tokens=output_tokens if usage_reported else None,
                total_tokens=(
                    input_tokens + output_tokens
                    if usage_reported else None
                ),
                duration_seconds=perf_counter() - started_at,
                tool_calls=tool_call_records,
            )
