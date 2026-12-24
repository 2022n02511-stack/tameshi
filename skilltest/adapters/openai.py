
import json
import os
from time import perf_counter
from skilltest.adapters.rate_limit import (
    RequestRateLimiter,
    get_provider_rate_limiter,
)
from openai import (
    OpenAI,
    APITimeoutError,
    APIConnectionError,
    APIStatusError,
)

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




def classify_openai_error(error):
    if isinstance(error, (TimeoutError, APITimeoutError)):
        return "timeout"
    if isinstance(error, APIStatusError):
        if error.status_code in (401, 403):
            return "authentication_error"
        if error.status_code == 429:
            return "rate_limit"
        if error.status_code >= 500:
            return "server_error"
        return "provider_api_error"
    if isinstance(error, APIConnectionError):
        return "connection_error"
    return classify_common_error(error)

def convert_tools_to_openai(tool_definitions=None):

    if tool_definitions is None:
        tool_definitions = TOOL_DEFINITIONS

    openai_tools = []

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

        openai_tools.append({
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

    return openai_tools


class OpenAIAdapter:
    def __init__(
        self,
        model: str = "gpt-4o-mini",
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

        api_key = os.environ.get("OPENAI_API_KEY")

        if not api_key:
            raise RuntimeError(
                "OPENAI_API_KEY environment variable is not set"
            )

        self.client = OpenAI(
            api_key=api_key,
            max_retries=0,
        )
        self.model = model
        self.rate_limiter = (
            rate_limiter
            if rate_limiter is not None
            else get_provider_rate_limiter("openai")
        )
        self.max_tool_calls = max_tool_calls
        self.tool_profile = tool_profile
        self.tool_definitions = get_tool_definitions(tool_profile)
        self.valid_tool_names = {
            tool["name"] for tool in self.tool_definitions
        }

    def _create_completion(self, **kwargs):
        self.rate_limiter.wait()
        return self.client.chat.completions.create(**kwargs)

    def list_models(self) -> list[str]:
        """Return models available through this OpenAI account."""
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
                response = retry_api_call(
                    lambda: self._create_completion(
                        model=self.model,
                        messages=messages,
                        tools=convert_tools_to_openai(self.tool_definitions),
                        tool_choice="auto",
                    ),
                    should_retry=lambda error: classify_openai_error(error) in {
                        "rate_limit",
                        "server_error",
                        "connection_error",
                        "timeout",
                    },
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
                        success=bool((message.content or "").strip()),
                        error=(
                            None if (message.content or "").strip()
                            else safe_error_message("empty_response")
                        ),
                        failure_category=(
                            None if (message.content or "").strip()
                            else "empty_response"
                        ),
                        input_tokens=input_tokens if usage_reported else None,
                        output_tokens=output_tokens if usage_reported else None,
                        total_tokens=total_tokens if usage_reported else None,
                        duration_seconds=perf_counter() - started_at,
                        tool_calls=tool_call_records,
                    )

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

                        if tool_name not in self.valid_tool_names:
                            raise ValueError(
                                f"Unknown tool name: {tool_name}"
                            )

                        arguments = json.loads(
                            tool_call.function.arguments
                        )

                        if not isinstance(arguments, dict):
                            raise ValueError(
                                "Tool arguments must be a JSON object"
                            )

                        tool_result = execute_registered_tool(
                            tool_name,
                            arguments,
                            task.workspace,
                            tool_profile=self.tool_profile,
                        )

                        result = {
                            "success": True,
                            "result": tool_result,
                        }

                    except Exception as exc:
                        result = {
                            "success": False,
                            "error": safe_tool_error_message(exc),
                        }

                    tool_duration = perf_counter() - tool_started_at

                    tool_call_records.append(
                        ToolCallRecord(
                            name=tool_name,
                            arguments=arguments,
                            success=result["success"],
                            duration_seconds=tool_duration,
                            error=result.get("error"),
                        )
                    )

                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(
                            result,
                            ensure_ascii=False,
                            default=str,
                        ),
                    })

            # Tool-call limit reached. Ask the model to finish.
            messages.append({
                "role": "user",
                "content": (
                    "You have reached the tool-call limit. "
                    "Do not request more tools. Give your final response "
                    "using the information already available."
                ),
            })

            final_response = retry_api_call(
                lambda: self._create_completion(
                    model=self.model,
                    messages=messages,
                ),
                should_retry=lambda error: classify_openai_error(error) in {
                    "rate_limit",
                    "server_error",
                    "connection_error",
                    "timeout",
                },
            )

            if final_response.usage:
                usage_reported = True
                input_tokens += final_response.usage.prompt_tokens or 0
                output_tokens += final_response.usage.completion_tokens or 0
                total_tokens += final_response.usage.total_tokens or 0

            return AgentResult(
                response=final_response.choices[0].message.content or "",
                success=bool(
                    (final_response.choices[0].message.content or "").strip()
                ),
                error=(
                    None
                    if (final_response.choices[0].message.content or "").strip()
                    else safe_error_message("empty_response")
                ),
                failure_category=(
                    None
                    if (final_response.choices[0].message.content or "").strip()
                    else "empty_response"
                ),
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
                error=safe_error_message(classify_openai_error(exc)),
                failure_category=classify_openai_error(exc),
                input_tokens=input_tokens if usage_reported else None,
                output_tokens=output_tokens if usage_reported else None,
                total_tokens=total_tokens if usage_reported else None,
                duration_seconds=perf_counter() - started_at,
                tool_calls=tool_call_records,
            )
