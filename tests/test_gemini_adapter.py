
from pathlib import Path
from tempfile import TemporaryDirectory

from skilltest.adapters.base import AgentTask
from skilltest.adapters.gemini import GeminiAdapter


def test_gemini_adapter():
    adapter = GeminiAdapter()

    with TemporaryDirectory() as temp:
        workspace = Path(temp)

        task = AgentTask(
            prompt="""
            Perform these operations using the available tools:

            1. List the files in the workspace.
            2. Create a file called agent_test.py containing:
               print("SkillTest works!")
            3. Read agent_test.py.
            4. Search the workspace for "SkillTest works!".
            5. Edit agent_test.py, replacing "SkillTest works!"
               with "Gemini integration works!".

            Finally, explain what you did.
            """,
            workspace=workspace,
        )

        result = adapter.run(task)

        print("Success:", result.success)
        print("Response:", result.response)
        print("Error:", result.error)

        assert result.success, result.error

        final_content = (
            workspace / "agent_test.py"
        ).read_text(encoding="utf-8")

        assert final_content == 'print("Gemini integration works!")'

        print("\nGemini integration test passed!")


if __name__ == "__main__":
    test_gemini_adapter()
