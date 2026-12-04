from pathlib import Path

from skilltest.adapters.base import AgentTask
from skilltest.adapters.groq import GroqAdapter


adapter = GroqAdapter()

task = AgentTask(
    prompt="List all files in my workspace using the list_files tool.",
    workspace=Path("."),
)

result = adapter.run(task)

print("Success:", result.success)
print("Response:", result.response)
print("Error:", result.error)