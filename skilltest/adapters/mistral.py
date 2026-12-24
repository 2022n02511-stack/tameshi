
import json
import os
from time import perf_counter
from skilltest.adapters.rate_limit import (
    RequestRateLimiter,
    get_provider_rate_limiter,
)
import httpx

from skilltest.adapters.retry import retry_api_call
from skilltest.adapters.errors import (
    classify_common_error,
    safe_error_message,
    safe_tool_error_message,
)
from mistralai.client.errors import (
    SDKError,
    HTTPValidationError,
    ResponseValidationError,
    NoResponseError,
)
from mistralai.client.utils.retries import RetryConfig, BackoffStrategy
from mistralai.client import Mistral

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


def classify_mistral_error(error):
    if isinstance(error, (TimeoutError, httpx.TimeoutException)):
        return "timeout"
    if isinstance(error, (httpx.ConnectError, httpx.NetworkError)):
        return "connection_error"
    if isinstance(error, NoResponseError):
        return "connection_error"

    response = getattr(error, "raw_response", None)
    if response is None:
        response = getattr(error, "response", None)

    if response is not None:
        status_code = getattr(response, "status_code", None)
        if status_code in (401, 403):
            return "authentication_error"
        if status_code == 429:
            return "rate_limit"
        if status_code is not None and status_code >= 500:
            return "server_error"
        if status_code is not None:
            return "provider_api_error"

    if isinstance(error, (SDKError, HTTPValidationError, ResponseValidationError)):
        return "provider_api_error"

    if (
        type(error).__name__ == "APIConnectionError"
        and type(error).__module__.startswith("mistralai")
    ):
        return "provider_api_error"

    return classify_common_error(error)

def convert_tools_to_mistral(tool_definitions=None):
    if tool_definitions is None:
        tool_definitions = TOOL_DEFINITIONS

    mistral_tools = []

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
        tool_profile: str = "full",
        rate_limiter: RequestRateLimiter | None = None,
    ):
        if (
            isinstance(max_tool_calls, bool)
            or not isinstance(max_tool_calls, int)
            or max_tool_calls < 0
        ):
            raise ValueError("max_tool_calls must be a non-negative integer")

        api_key = os.environ.get("MISTRAL_API_KEY")

        if not api_key:
            raise RuntimeError(
                "MISTRAL_API_KEY environment variable is not set"
            )

        self.client = Mistral(
            api_key=api_key,
            retry_config=RetryConfig(
                strategy="none",
                backoff=BackoffStrategy(
                    initial_interval=1000,
                    max_interval=30000,
                    exponent=2.0,
                    max_elapsed_time=30000,
                ),
                retry_connection_errors=False,
            ),
        )
        self.model = model
        self.rate_limiter = (
            rate_limiter
            if rate_limiter is not None
            else get_provider_rate_limiter("mistral")
        )
        self.max_tool_calls = max_tool_calls
        self.tool_profile = tool_profile
        self.tool_definitions = get_tool_definitions(tool_profile)
        self.valid_tool_names = {
            tool["name"] for tool in self.tool_definitions
        }
        self.tools = convert_tools_to_mistral(self.tool_definitions)

    def _create_completion(self, **kwargs):
        self.rate_limiter.wait()
        return self.client.chat.complete(**kwargs)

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
                response = retry_api_call(
                    lambda: self._create_completion(
                        model=self.model,
                        messages=messages,
                        tools=self.tools,
                        tool_choice="auto",
                    ),
                    should_retry=lambda error: classify_mistral_error(error) in {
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

                        if tool_name not in self.valid_tool_names:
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

            final_response = retry_api_call(
                lambda: self._create_completion(
                    model=self.model,
                    messages=messages,
                ),
                should_retry=lambda error: classify_mistral_error(error) in {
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
                error=safe_error_message(classify_mistral_error(exc)),
                failure_category=classify_mistral_error(exc),
                input_tokens=input_tokens if usage_reported else None,
                output_tokens=output_tokens if usage_reported else None,
                total_tokens=total_tokens if usage_reported else None,
                duration_seconds=perf_counter() - started_at,
                tool_calls=tool_call_records,
            )
