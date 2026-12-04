import os
from openai import OpenAI
from skilltest.adapters.base import AgentTask, AgentResult
from skilltest.tools import execute_tool
import json

LIST_FILES_TOOL = {
    "type": "function",
    "function": {
        "name": "list_files",
        "description": "List files and directories in the assigned workspace.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative directory path. Defaults to the workspace root."
                }
            },
            "required": [],
        },
    },
}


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
                {"role": "user", "content": task.prompt},
            ]

            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=[LIST_FILES_TOOL],
                tool_choice="auto",
            )

            text = response.choices[0].message.content or ""

            message = response.choices[0].message

            if message.tool_calls:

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
                    arguments = json.loads(tool_call.function.arguments)

                    tool_result = execute_tool(
                        tool_name,
                        arguments,
                        task.workspace,
                    )

                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(tool_result),
                    })

                    print("Tool executed:", tool_name)
                    print("Result:", tool_result)

            final_response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
            )

            final_text = final_response.choices[0].message.content or ""

            return AgentResult(
                response=final_text,
                success=True,
            )

            

        except Exception as exc:
            return AgentResult(
                response="",
                success=False,
                error=str(exc),
            )