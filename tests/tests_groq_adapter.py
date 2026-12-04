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