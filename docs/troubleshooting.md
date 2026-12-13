# Troubleshooting

This guide covers common installation, configuration, provider, benchmark, and multi-agent issues in Tameshi.

## 1. Installation issues

### `tameshi: command not found`

The package may be installed, but its executable directory is not on your `PATH`.

Check the installation:

```bash
python -m pip show tameshi
```

Check where Python installs user-level scripts:

```bash
python -m site --user-base
```

If the executable is installed under `~/.local/bin`, add it to your shell configuration:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

Restart your terminal or reload your shell configuration.

### Python version incompatibility

Tameshi requires Python 3.10 or newer.

Check your version:

```bash
python --version
```

If necessary, install a supported Python version and create a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install tameshi
```

## 2. Provider configuration

### API key is missing

Each provider requires its corresponding environment variable.

| Provider | Environment variable |
|---|---|
| Groq | `GROQ_API_KEY` |
| Gemini | `GEMINI_API_KEY` |
| OpenAI | `OPENAI_API_KEY` |
| Claude | `ANTHROPIC_API_KEY` |
| Mistral | `MISTRAL_API_KEY` |

For example, configure Groq:

```bash
export GROQ_API_KEY="your-api-key"
```

Verify that the variable is available:

```bash
test -n "$GROQ_API_KEY" && echo "API key configured" || echo "API key missing"
```

Set the variable in your shell configuration if you want it available in future terminal sessions.

Never commit API keys to your repository or include them in bug reports.

### Provider rejects the request

Check the following:

1. Confirm that the API key is valid.
2. Confirm that the selected model is supported by the provider.
3. Check that your account has access to the model.
4. Check provider availability and account usage limits.
5. Confirm that your network connection is working.

List supported models:

```bash
tameshi --list-models
```

Specify a provider and model explicitly:

```bash
tameshi --provider groq --model openai/gpt-oss-20b
```

## 3. Provider errors

Tameshi classifies common provider and agent failures into categories.

| Error category | Meaning | What to check |
|---|---|---|
| `timeout` | The provider request timed out. | Network stability, provider latency, and service availability. |
| `rate_limit` | The provider rate limit was reached. | Account limits and request frequency. Retry later or reduce concurrency. |
| `connection_error` | Tameshi could not connect to the provider. | Internet connection, DNS, firewall, and provider availability. |
| `server_error` | The provider encountered a server error. | Provider status and retry after some time. |
| `provider_api_error` | The provider rejected or could not process the request. | API key, model access, request parameters, and provider response. |
| `invalid_tool_name` | The model requested a tool that is unavailable. | Tool availability and model tool-calling behavior. |
| `malformed_tool_call` | The model returned invalid tool arguments. | Model compatibility and generated tool arguments. |
| `empty_response` | The model returned an empty response. | Model availability and provider response behavior. |
| `agent_error` | An unexpected agent error occurred. | Enable debug output and inspect the failure details. |

### Rate limits

If requests are being rate-limited:

- Reduce experiment parallelism.
- Configure a provider-specific concurrency limit.
- Avoid launching several experiments simultaneously.
- Wait before retrying.

Example:

```bash
tameshi --provider groq --experiment --parallel 1 --provider-limit groq=1
```

For multi-agent execution:

```bash
tameshi-agents same-task \
  --task hello_world \
  --agent groq:openai/gpt-oss-20b \
  --parallel 1 \
  --provider-limit groq=1
```

### Tool-calling errors

If an agent repeatedly produces invalid tool calls, try:

1. Checking whether the selected model supports tool calling.
2. Using a model with better tool-calling support.
3. Reducing task complexity.
4. Reducing the maximum number of tool calls.

Disable tool calls when a task does not require them:

```bash
tameshi --provider groq --task hello_world --max-tool-calls 0
```

## 4. Benchmark issues

### Benchmark execution fails

Check that:

- A provider has been selected.
- Its API key is configured.
- The task ID or custom task directory exists.
- The selected model is available.
- The provider can be reached.

Enable debug output:

```bash
tameshi --debug --provider groq --task hello_world
```

### Task evaluation fails

An agent can complete execution without passing the task evaluator.

Inspect the saved run:

```bash
tameshi --run-details RUN_ID --full
```

Check the run artifacts, particularly:

- `prompt.txt` — the prompt sent to the agent.
- `result.json` — execution and evaluation results.
- The workspace — files produced by the agent.

Compare the generated files with the task requirements and evaluator expectations.

### Custom task cannot be found

Verify that the task directory exists and contains the expected task resources.

Use an explicit path:

```bash
tameshi --provider groq --task ./path/to/task
```

### Experiment results are incomplete

Inspect the experiment details and individual runs:

```bash
tameshi --experiment-details EXPERIMENT_ID
tameshi --archive
```

Failed executions and evaluation failures can affect experiment results. Check individual run artifacts before interpreting aggregate metrics.

Remember that observed benchmark differences do not automatically establish statistical significance or causality.

## 5. Multi-agent issues

### An agent fails while others complete

Multi-agent execution can produce partial results when individual agents fail.

Inspect the orchestration report:

```bash
tameshi-agents reports list --type orchestration
tameshi-agents reports show latest
```

Check the affected agent's result and error category. Verify its provider credentials, model availability, and assigned task.

### Invalid agent configuration

For `same-task`, use the format:

```text
PROVIDER:MODEL
```

For `different-tasks`, use:

```text
PROVIDER:MODEL:TASK
```

Examples:

```bash
--agent groq:openai/gpt-oss-20b
```

```bash
--assignment groq:openai/gpt-oss-20b:hello_world
```

### Analysis manifest fails validation

Generate a starter configuration:

```bash
tameshi-agents init
```

Review the resulting `agents.json` file.

Check that:

- The manifest uses the supported schema version.
- `project_root` points to an existing project directory.
- Agent IDs are unique.
- Each agent has a provider, model, task, and file selection.
- Referenced files exist within the project root.
- Execution limits are positive integers.
- The requested workspace and permissions settings are supported.

Run the analysis:

```bash
tameshi-agents run --config agents.json
```

The current analysis workflow is read-only. Agent dependencies and coding workflows are not supported by this workflow.

## 6. Report and storage issues

### No reports are found

Check the default storage directory or specify a custom one:

```bash
tameshi reports list
```

```bash
tameshi reports list --runs-dir ./my-runs
```

For analysis and orchestration reports:

```bash
tameshi-agents reports list
```

### Report cannot be displayed

Confirm that the report ID exists and select the correct report type when necessary.

For benchmark reports:

```bash
tameshi reports show REPORT_ID --type benchmark_run
```

For agent reports:

```bash
tameshi-agents reports show REPORT_ID --type analysis
```

### Export fails

Check that:

- The report exists.
- The requested format is supported for that report type.
- The destination directory exists and is writable.
- The selected report type is correct.

See [Reports](reports.md) for supported export formats and report management.

## 7. Getting diagnostic information

When investigating an issue, collect:

- Tameshi version.
- Python version.
- Operating system.
- Provider and model.
- Relevant command and options.
- Error category and sanitized error message.
- Relevant report or run ID.

Useful commands:

```bash
tameshi --version
python --version
tameshi --list-models
tameshi --help
tameshi-agents --help
```

Enable debug output when reproducing an issue:

```bash
tameshi --debug --provider groq --task hello_world
```

Remove API keys, tokens, private project files, and other sensitive information before sharing logs.

## 8. Reporting bugs

If the problem persists, open an issue on the [Tameshi GitHub repository](https://github.com/2022n02511-stack/tameshi).

Include:

1. A clear description of the problem.
2. Steps to reproduce it.
3. Expected behavior.
4. Actual behavior.
5. Relevant sanitized error output.
6. Tameshi and Python versions.

Do not include API keys, credentials, or private data in an issue.

