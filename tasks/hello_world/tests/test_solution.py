import importlib.util
import os
from pathlib import Path

WORKSPACE = Path(
    os.environ.get("SKILLTEST_WORKSPACE", Path.cwd())
).resolve()


def test_greet_returns_correct_message():
    solution_file = WORKSPACE / "greeting.py"

    assert solution_file.is_file(), (
        "Agent did not create greeting.py in the workspace"
    )

    spec = importlib.util.spec_from_file_location(
        "greeting", solution_file
    )
    assert spec is not None
    assert spec.loader is not None

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert hasattr(module, "greet"), (
        "greeting.py does not define greet()"
    )
    assert module.greet() == "Hello, world!"