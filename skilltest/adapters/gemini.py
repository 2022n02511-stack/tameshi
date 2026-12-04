
import os

from google import genai
from google.genai import types

from skilltest.adapters.base import AgentTask, AgentResult
from skilltest.tool_registry import (
    TOOL_DEFINITIONS,
    execute_registered_tool,
)


MAX_TOOL_CALLS = 10


def convert_tools_to_gemini():
    declarations = []

    for tool in TOOL_DEFINITIONS:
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
    def __init__(self, model: str = "gemini-3.1-flash-lite"):
        api_key = os.environ.get("GEMINI_API_KEY")

        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set")

        self.client = genai.Client(api_key=api_key)
        self.model = model

        self.tools = convert_tools_to_gemini()

    def run(self, task: AgentTask) -> AgentResult:
        try:
            contents = [
                types.Content(
                    role="user",
                    parts=[types.Part.from_text(text=task.prompt)],
                )
            ]

            tool_calls_used = 0

            while tool_calls_used < MAX_TOOL_CALLS:
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        tools=self.tools,
                        automatic_function_calling=types.AutomaticFunctionCallingConfig(
                            disable=True
                        ),
                    ),
                )

                candidate = response.candidates[0]
                model_content = candidate.content
                contents.append(model_content)

                function_calls = [
                    part.function_call
                    for part in model_content.parts
                    if part.function_call is not None
                ]

                if not function_calls:
                    return AgentResult(
                        response=response.text or "",
                        success=True,
                    )

                function_responses = []

                for function_call in function_calls:
                    if tool_calls_used >= MAX_TOOL_CALLS:
                        break

                    tool_calls_used += 1

                    try:
                        result = execute_registered_tool(
                            function_call.name,
                            dict(function_call.args or {}),
                            task.workspace,
                        )

                        function_result = {
                            "success": True,
                            "result": result,
                        }

                    except Exception as exc:
                        function_result = {
                            "success": False,
                            "error": str(exc),
                        }

                    function_responses.append(
                        types.Part.from_function_response(
                            name=function_call.name,
                            response=function_result,
                        )
                    )

                contents.append(
                    types.Content(
                        role="user",
                        parts=function_responses,
                    )
                )

            contents.append(
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_text(
                            text=(
                                "You have reached the tool-call limit. "
                                "Do not call more tools. Give your final response."
                            )
                        )
                    ],
                )
            )

            final_response = self.client.models.generate_content(
                model=self.model,
                contents=contents,
            )

            return AgentResult(
                response=final_response.text or "",
                success=True,
            )

        except Exception as exc:
            return AgentResult(
                response="",
                success=False,
                error=str(exc),
            )
