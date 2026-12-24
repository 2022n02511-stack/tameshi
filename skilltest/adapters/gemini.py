
import os
from time import perf_counter
from google.genai import errors as genai_errors
from google import genai
from google.genai import types
from skilltest.adapters.rate_limit import (
    RequestRateLimiter,
    get_provider_rate_limiter,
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

def classify_gemini_error(error):
    if isinstance(error, genai_errors.APIError):
        if error.code in (401, 403):
            return "authentication_error"
        if error.code == 429:
            return "rate_limit"
        if error.code is not None and error.code >= 500:
            return "server_error"
        return "provider_api_error"
    return classify_common_error(error)

def convert_tools_to_gemini(tool_definitions=None):
    if tool_definitions is None:
        tool_definitions = TOOL_DEFINITIONS

    declarations = []

    for tool in tool_definitions:
        properties = {}
        required = []

        for name, definition in tool["parameters"].items():
            properties[name] = types.Schema(
                type=types.Type.STRING,
                description=definition.get("description", ""),
            )

            if definition["required"]:
                required.append(name)

        declarations.append(
            types.FunctionDeclaration(
                name=tool["name"],
                description=tool["description"],
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties=properties,
                    required=required,
                ),
            )
        )

    return [
        types.Tool(function_declarations=declarations)
    ]


class GeminiAdapter:
    def __init__(
        self,
        model: str = "gemini-3.1-flash-lite",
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

        api_key = os.environ.get("GEMINI_API_KEY")

        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set")

        self.client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=15000,
                retry_options=types.HttpRetryOptions(
                    attempts=1,
                ),
            ),
        )
        self.model = model
        self.rate_limiter = (
            rate_limiter
            if rate_limiter is not None
            else get_provider_rate_limiter("gemini")
        )
        self.max_tool_calls = max_tool_calls
        self.tool_profile = tool_profile
        self.tool_definitions = get_tool_definitions(tool_profile)
        self.valid_tool_names = {
            tool["name"] for tool in self.tool_definitions
        }
        self.tools = convert_tools_to_gemini(self.tool_definitions)

    def _generate_content(self, **kwargs):
        self.rate_limiter.wait()
        return self.client.models.generate_content(**kwargs)

    def list_models(self) -> list[str]:
        """Return Gemini models that support content generation."""
        models = []

        for model in self.client.models.list():
            supported_actions = (
                getattr(model, "supported_actions", None) or []
            )

            if "generateContent" not in supported_actions:
                continue

            name = getattr(model, "name", None)

            if name:
                models.append(name.removeprefix("models/"))

        return sorted(set(models))

    def run(self, task: AgentTask) -> AgentResult:
        started_at = perf_counter()
        tool_call_records = []

        input_tokens = 0
        output_tokens = 0
        total_tokens = 0
        usage_reported = False

        try:
            contents = [
                types.Content(
                    role="user",
                    parts=[types.Part.from_text(text=task.prompt)],
                )
            ]

            tool_calls_used = 0

            while tool_calls_used < self.max_tool_calls:
                response = retry_api_call(
                    lambda: self._generate_content(
                        model=self.model,
                        contents=contents,
                        config=types.GenerateContentConfig(
                            tools=self.tools,
                            automatic_function_calling=types.AutomaticFunctionCallingConfig(
                                disable=True
                            ),
                        ),
                    ),
                    should_retry=lambda error: classify_gemini_error(error) in {
                        "rate_limit",
                        "server_error",
                        "connection_error",
                        "timeout",
                    },
                )

                usage = response.usage_metadata

                if usage:
                    usage_reported = True
                    input_tokens += usage.prompt_token_count or 0
                    output_tokens += usage.candidates_token_count or 0
                    total_tokens += usage.total_token_count or 0

                if not response.candidates:
                    raise RuntimeError("Gemini returned no candidates")

                candidate = response.candidates[0]
                model_content = candidate.content

                if model_content is None:
                    raise RuntimeError("Gemini returned an empty candidate")

                contents.append(model_content)

                function_calls = [
                    part.function_call
                    for part in model_content.parts
                    if part.function_call is not None
                ]

                if not function_calls:
                    return AgentResult(
                        response=response.text or "",
                        success=bool((response.text or "").strip()),
                        error=(
                            None if (response.text or "").strip()
                            else safe_error_message("empty_response")
                        ),
                        failure_category=(
                            None if (response.text or "").strip()
                            else "empty_response"
                        ),
                        input_tokens=input_tokens if usage_reported else None,
                        output_tokens=output_tokens if usage_reported else None,
                        total_tokens=total_tokens if usage_reported else None,
                        duration_seconds=perf_counter() - started_at,
                        tool_calls=tool_call_records,
                    )

                function_responses = []

                for function_call in function_calls:
                    tool_name = function_call.name
                    arguments = dict(function_call.args or {})
                    tool_started_at = perf_counter()

                    if tool_calls_used >= self.max_tool_calls:
                        function_result = {
                            "success": False,
                            "error": "Tool-call limit reached; call was not executed",
                        }
                    else:
                        tool_calls_used += 1

                        try:
                            if tool_name not in self.valid_tool_names:
                                raise ValueError(
                                    f"Unknown tool name: {tool_name}"
                                )

                            result = execute_registered_tool(
                                tool_name,
                                arguments,
                                task.workspace,
                                tool_profile=self.tool_profile,
                            )

                            function_result = {
                                "success": True,
                                "result": result,
                            }

                        except Exception as exc:
                            function_result = {
                                "success": False,
                                "error": safe_tool_error_message(exc),
                            }

                    tool_call_records.append(
                        ToolCallRecord(
                            name=tool_name,
                            arguments=arguments,
                            success=function_result["success"],
                            duration_seconds=perf_counter() - tool_started_at,
                            error=function_result.get("error"),
                        )
                    )

                    function_responses.append(
                        types.Part.from_function_response(
                            name=tool_name,
                            response=function_result,
                        )
                    )

                contents.append(
                    types.Content(
                        role="user",
                        parts=function_responses,
                    )
                )

            # Tool-call limit reached: request a final answer.
            contents.append(
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(
                            text=(
                                "You have reached the tool-call limit. "
                                "Do not request more tools. Give your final response "
                                "using the information already available."
                            )
                        )
                    ],
                )
            )

            final_response = retry_api_call(
                lambda: self._generate_content(
                    model=self.model,
                    contents=contents,
                ),
                should_retry=lambda error: classify_gemini_error(error) in {
                    "rate_limit",
                    "server_error",
                    "connection_error",
                    "timeout",
                },
            )

            usage = final_response.usage_metadata

            if usage:
                usage_reported = True
                input_tokens += usage.prompt_token_count or 0
                output_tokens += usage.candidates_token_count or 0
                total_tokens += usage.total_token_count or 0

            return AgentResult(
                response=final_response.text or "",
                success=bool((final_response.text or "").strip()),
                error=(
                    None if (final_response.text or "").strip()
                    else safe_error_message("empty_response")
                ),
                failure_category=(
                    None if (final_response.text or "").strip()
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
                error=safe_error_message(classify_gemini_error(exc)),
                input_tokens=input_tokens if usage_reported else None,
                output_tokens=output_tokens if usage_reported else None,
                total_tokens=total_tokens if usage_reported else None,
                duration_seconds=perf_counter() - started_at,
                tool_calls=tool_call_records,
                failure_category=classify_gemini_error(exc),
            )
