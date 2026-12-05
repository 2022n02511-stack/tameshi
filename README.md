# Tameshi

**A benchmark and evaluation framework for AI agents.**

Tameshi runs AI agents against repeatable coding tasks, evaluates their work using automated tests, and records execution artifacts and usage metrics. It supports multiple model providers and lets you compare baseline, skill-assisted, and control-assisted agent runs.

## Features

- **Multi-provider support:** Groq, Google Gemini, OpenAI, Anthropic Claude, and Mistral.
- **Automated evaluation:** Run task-specific pytest tests against an agent's output.
- **Tool-call limits:** Configure the maximum number of tool calls an agent can make per run.
- **Experiments:** Compare baseline, skill, and control conditions across multiple repetitions.
- **Run archives:** Keep execution results and artifacts for later inspection.
- **Reports:** View archive summaries, historical usage, and detailed run or experiment artifacts.
- **Exports:** Export archive reports as JSON, HTML, or plain text.
- **Bundled examples:** Get started with included benchmark tasks, skills, and control documents.

## Requirements

- Python 3.10 or later
- An API key for at least one supported provider

## Installation

Clone the repository:

```bash
git clone https://github.com/YOUR_USERNAME/tameshi.git
cd tameshi
```

Install the project:

```bash
python -m pip install .
```

For development, install it in editable mode:

```bash
python -m pip install -e .
```

The `tameshi` command will then be available in your environment.

> Tameshi's public PyPI release is not yet available. Until it is published, install it from the repository.

## Provider configuration

Set the API key for the provider you want to use.

| Provider | Environment variable |
|---|---|
| Groq | `GROQ_API_KEY` |
| Gemini | `GEMINI_API_KEY` |
| OpenAI | `OPENAI_API_KEY` |
| Claude | `ANTHROPIC_API_KEY` |
| Mistral | `MISTRAL_API_KEY` |

For example, on Linux or macOS:

```bash
export GROQ_API_KEY="your-api-key"
```

On Windows PowerShell:

```powershell
$env:GROQ_API_KEY = "your-api-key"
```

Use the corresponding variable for your chosen provider.

## Quick start

Run the bundled `hello_world` task:

```bash
tameshi --provider groq --model YOUR_MODEL_ID
```

Tameshi uses the bundled `hello_world` task by default. The task asks the agent to create a Python greeting function and evaluates the result using its included tests.

To see available models for a provider:

```bash
tameshi --provider groq --list-models
```

To use a different task:

```bash
tameshi --provider groq --model YOUR_MODEL_ID --task path/to/task
```

## Tool-call budget

By default, an agent can make up to 10 tool calls per run.

```bash
tameshi --provider groq --model YOUR_MODEL_ID --max-tool-calls 20
```

Set the limit to zero to disable tool execution:

```bash
tameshi --provider groq --model YOUR_MODEL_ID --max-tool-calls 0
```

Negative values are rejected.

## Experiments

Tameshi supports experiments with three conditions:

- **Baseline:** The agent runs without an additional skill or control document.
- **Skill:** The agent runs with the supplied skill document.
- **Control:** The agent runs with the supplied control document.

Each condition is repeated to help evaluate consistency.

Run an experiment:

```bash
tameshi \
  --provider groq \
  --model YOUR_MODEL_ID \
  --experiment \
  --skill skilltest/resources/skills/python/SKILL.md \
  --control skilltest/resources/controls/python-reference.md \
  --repetitions 5
```

The default is five repetitions per condition. Change it with `--repetitions`:

```bash
tameshi --provider groq --model YOUR_MODEL_ID \
  --experiment \
  --skill path/to/SKILL.md \
  --control path/to/control.md \
  --repetitions 10
```

Both `--skill` and `--control` are required when using `--experiment`.

## Reports and archives

### View the global archive

```bash
tameshi --archive
```

Filter the archive by provider or model:

```bash
tameshi --archive --provider groq
tameshi --archive --model YOUR_MODEL_ID
tameshi --archive --provider groq --model YOUR_MODEL_ID
```

### Export archive reports

JSON:

```bash
tameshi --archive --export json
```

HTML:

```bash
tameshi --archive --export html
```

Plain text:

```bash
tameshi --archive --export txt
```

Exports can also be filtered:

```bash
tameshi --archive --provider groq --export html
```

### View historical usage

```bash
tameshi --provider groq --model YOUR_MODEL_ID --usage
```

### Inspect individual artifacts

Inspect an experiment:

```bash
tameshi --experiment-details EXPERIMENT_ID
```

Inspect an individual run:

```bash
tameshi --run-details RUN_ID
```

Use `--full` to include complete prompts, responses, and tool arguments:

```bash
tameshi --run-details RUN_ID --full
```

## Run storage

By default, Tameshi stores runs in a platform-specific application data directory:

| Platform | Default directory |
|---|---|
| Linux | `~/.local/share/tameshi/runs` |
| macOS | `~/Library/Application Support/tameshi/runs` |
| Windows | `%LOCALAPPDATA%\tameshi\runs` |

On Linux, setting `XDG_DATA_HOME` changes the base directory.

You can override the location with `--runs-dir`:

```bash
tameshi --provider groq --model YOUR_MODEL_ID \
  --runs-dir ./my-runs
```

The same option is available for archive and report commands.

## Creating your own tasks

A task is a directory containing a `task.json` file and the directories referenced by that configuration.

Example structure:

```text
my-task/
├── task.json
├── setup/
│   └── starter.py
└── tests/
    └── test_solution.py
```

Example `task.json`:

```json
{
  "id": "my_task",
  "description": "A short description of the task.",
  "prompt": "Tell the agent what it needs to accomplish.",
  "setup_dir": "setup",
  "tests_dir": "tests",
  "timeout_seconds": 30
}
```

- `id`: Unique task identifier.
- `description`: Short description of the task.
- `prompt`: Instructions provided to the agent.
- `setup_dir`: Directory containing starter files copied into the task workspace.
- `tests_dir`: Directory containing pytest evaluation tests.
- `timeout_seconds`: Evaluation timeout in seconds.

Run your task with:

```bash
tameshi --provider groq --model YOUR_MODEL_ID --task ./my-task
```

The evaluator uses the task's tests to check the agent's work.

## Development

Install the project and run the test suite:

```bash
python -m pip install -e .
python -m pytest
```

Provider adapter tests use mocked SDK calls, so the test suite does not require live provider API keys.

## CLI reference

```bash
tameshi --help
```

| Option | Description |
|---|---|
| `--version` | Display the installed version |
| `--provider` | Select a provider |
| `--task` | Select a task directory |
| `--model` | Select a model ID |
| `--max-tool-calls` | Set the maximum agent tool calls per run |
| `--runs-dir` | Override the run storage directory |
| `--list-models` | List models available to the selected provider |
| `--usage` | Display historical usage |
| `--archive` | Display the global archive |
| `--export` | Export the archive as `json`, `html`, or `txt` |
| `--experiment` | Run a baseline/skill/control experiment |
| `--repetitions` | Set repetitions per experiment condition |
| `--skill` | Path to a skill document |
| `--control` | Path to a control document |
| `--experiment-details` | Inspect an experiment's artifacts |
| `--run-details` | Inspect an individual run's artifacts |
| `--full` | Include full prompts, responses, and tool arguments in artifact reports |

## License

Add your chosen open-source license before publishing the project.
