from pathlib import Path

from skilltest.adapters.base import AgentTask
from skilltest.adapters.groq import GroqAdapter


adapter = GroqAdapter()

prompt = """
Perform these tasks using the available tools:

1. List the files in the workspace.
2. Create a file called agent_test.py containing:
   print("SkillTest works!")
3. Read agent_test.py.
4. Search the workspace for the text "SkillTest works!".
5. Edit agent_test.py to change "SkillTest works!" to "All tools work!".

Finally, explain what you did.
"""

task = AgentTask(
    prompt=prompt,
    workspace=Path("."),
)

result = adapter.run(task)

print("Success:", result.success)
print("Response:", result.response)
print("Error:", result.error)

assert result.success, result.error

# Execution duration
assert result.duration_seconds is not None
assert result.duration_seconds > 0

# Tool-call history
assert len(result.tool_calls) > 0

# Every recorded tool call has a duration
for call in result.tool_calls:
    assert call.duration_seconds is not None
    assert call.duration_seconds >= 0

# The file-writing operation was recorded correctly
write_calls = [
    call for call in result.tool_calls
    if call.name == "write_file"
]

assert write_calls
assert write_calls[0].success
assert write_calls[0].arguments["path"] == "agent_test.py"

# Token counts, when reported, must be non-negative
for token_count in (
    result.input_tokens,
    result.output_tokens,
    result.total_tokens,
):
    if token_count is not None:
        assert token_count >= 0