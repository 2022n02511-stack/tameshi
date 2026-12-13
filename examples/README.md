# Worked Example: Hello World Benchmark

This example demonstrates how to run a coding benchmark with Tameshi using a Groq model.

## 1. Install Tameshi

```bash
python -m pip install tameshi
```

## 2. Configure your API key

Set your Groq API key:

```bash
export GROQ_API_KEY="your-api-key"
```

## 3. Run the benchmark

Execute the built-in `hello_world` task:

```bash
tameshi --provider groq --model openai/gpt-oss-20b --task hello_world
```

## 4. Understand the task

Tameshi asks the agent to create `greeting.py` containing:

```python
def greet():
    return "Hello, world!"
```

The automated evaluator checks that:

- `greeting.py` exists in the benchmark workspace.
- The file defines a function named `greet`.
- Calling `greet()` returns exactly `"Hello, world!"`.

## 5. Inspect the results

Use the run ID printed by Tameshi to inspect the complete report:

```bash
tameshi --run-details RUN_ID
```

The report contains execution details and evaluation results.

## What this example demonstrates

A complete benchmark cycle: task execution, agent tool usage, automated evaluation, and result reporting.