# Multi-Agent Orchestration

Tameshi provides multi-agent workflows through the separate `tameshi-agents` CLI.

It supports two main approaches:

1. **Benchmark orchestration:** Run multiple agents against the same task or assign different tasks to different agents.
2. **Project analysis:** Use a JSON manifest to assign multiple agents read-only analysis tasks across project files.

## Installation and available commands

The `tameshi-agents` command is installed alongside Tameshi:

```bash
tameshi-agents --help
```

Available commands:

| Command | Purpose |
|---|---|
| `init` | Generate a starter `agents.json` |
| `same-task` | Run multiple agents against one task |
| `different-tasks` | Assign different tasks to different agents |
| `run` | Run read-only multi-file project analysis |
| `compare` | Compare saved benchmark results |
| `reports` | Discover, view, and export agent reports |
| `export` | Export an existing agent report |

## 1. Benchmark orchestration

Benchmark orchestration runs multiple agents through Tameshi's normal benchmark execution pipeline.

Each agent receives its own execution and workspace. Its result is evaluated using the task's configured evaluator.

### Same task, multiple agents

Use `same-task` to compare different providers or models on the same benchmark task.

```bash
tameshi-agents same-task \
  --task hello_world \
  --agent groq:openai/gpt-oss-20b \
  --agent gemini:gemini-3.1-flash-lite \
  --parallel 2
```

Each `--agent` argument uses this format:

```text
PROVIDER:MODEL
```

You can repeat `--agent` to add more agents.

All agents must receive the same task in this mode.

### Different tasks, different agents

Use `different-tasks` to assign a separate task to each agent.

```bash
tameshi-agents different-tasks \
  --assignment groq:openai/gpt-oss-20b:hello_world \
  --assignment gemini:gemini-3.1-flash-lite:buggy_calculator \
  --parallel 2
```

Each assignment uses:

```text
PROVIDER:MODEL:TASK
```

You can repeat `--assignment` to add more agents.

Each agent must receive a different task in this mode.

### Execution options

Both benchmark orchestration commands support:

| Option | Default | Description |
|---|---:|---|
| `--parallel` | 3 | Maximum concurrent agents |
| `--max-tool-calls` | 10 | Maximum tool calls per agent |
| `--runs-dir` | Tameshi default | Directory for benchmark results |
| `--provider-limit` | No additional limit | Limit concurrent agents for a provider |

Set `--max-tool-calls 0` to disable tool calls.

### Provider concurrency limits

You can restrict how many agents use a particular provider concurrently.

For example:

```bash
tameshi-agents same-task \
  --task hello_world \
  --agent groq:openai/gpt-oss-20b \
  --agent groq:openai/gpt-oss-20b \
  --agent gemini:gemini-3.1-flash-lite \
  --parallel 3 \
  --provider-limit groq=1
```

Provider limits use this format:

```text
PROVIDER=LIMIT
```

The option can be repeated for different providers.

An agent waiting for its provider's concurrency slot remains queued until a slot becomes available.

## 2. Multi-agent project analysis

The `run` command launches multiple agents to analyze files across a project.

Unlike benchmark orchestration, this workflow uses a JSON manifest to define:

- The project root.
- Agent roles and instructions.
- Provider and model selections.
- Files and directories each agent can inspect.
- Workspace and permission settings.
- Parallel execution and provider limits.

### Generate a starter manifest

Run:

```bash
tameshi-agents init
```

This creates `agents.json` in the current directory.

Specify a different output path:

```bash
tameshi-agents init --output configs/review.json
```

To overwrite an existing configuration:

```bash
tameshi-agents init --force
```

Edit the generated file before running the analysis.

### Manifest structure

The following is a simplified example:

```json
{
  "version": 1,
  "project_root": ".",
  "execution": {
    "parallel": 3,
    "provider_limits": {}
  },
  "shared_files": [],
  "agents": [
    {
      "id": "code-reviewer",
      "provider": "groq",
      "model": "YOUR_MODEL_ID",
      "role": "reviewer",
      "task": "Review the project for bugs and correctness issues. Report findings with file paths and explanations.",
      "permissions": "read_only",
      "workspace": {
        "mode": "isolated"
      },
      "files": ["."]
    }
  ]
}
```

### Manifest fields

**Top-level fields**

| Field | Description |
|---|---|
| `version` | Manifest schema version; currently `1` |
| `project_root` | Project directory, relative to the manifest file |
| `execution.parallel` | Maximum number of concurrent agents |
| `execution.provider_limits` | Optional provider-specific concurrency limits |
| `shared_files` | Shared project files or directories |
| `agents` | List of agent configurations |

**Agent fields**

| Field | Description |
|---|---|
| `id` | Unique agent identifier |
| `provider` | Provider name |
| `model` | Model identifier |
| `role` | Agent role, such as reviewer or analyst |
| `task` | Instructions assigned to the agent |
| `files` | Files and directories included in the agent's scope |
| `permissions` | `read_only` or `read_write` in the shared manifest schema |
| `workspace.mode` | `isolated` or `shared` in the shared manifest schema |
| `depends_on` | Optional agent dependency declarations |

The default role is `analyst`, permissions default to `read_only`, and workspace mode defaults to `isolated`.

### File scope and path validation

Paths in `files` and `shared_files` are resolved relative to `project_root`.

For example:

```json
{
  "files": [
    "skilltest/",
    "tests/",
    "pyproject.toml"
  ]
}
```

The manifest loader checks that:

- Paths exist.
- Paths refer to files or directories.
- Paths stay inside the configured project root.
- Agent IDs are unique and safe to use as directory names.
- Each agent has at least one file or directory in its scope.

### Run the analysis

After editing the manifest:

```bash
tameshi-agents run --config agents.json
```

Use a custom results directory:

```bash
tameshi-agents run \
  --config agents.json \
  --runs-dir ./analysis-results
```

Provider limits can also be overridden from the command line:

```bash
tameshi-agents run \
  --config agents.json \
  --provider-limit groq=1 \
  --provider-limit gemini=2
```

Command-line provider limits override matching limits from the manifest.

### Current analysis limitations

The shared manifest schema defines additional capabilities, but the current analysis runner enforces these restrictions:

- Agents must use `read_only` permissions.
- Agents must use `isolated` workspaces.
- `depends_on` dependencies are not supported.

The analysis runner rejects manifests that request unsupported settings rather than silently ignoring them.

## 3. Reports

Tameshi saves orchestration and analysis reports under its application data directory, alongside other Tameshi results.

List agent reports:

```bash
tameshi-agents reports list
```

Filter by report type:

```bash
tameshi-agents reports list --type analysis
tameshi-agents reports list --type orchestration
```

### View a report

Use a report ID:

```bash
tameshi-agents reports show REPORT_ID
```

Use `latest` to display the most recent matching report:

```bash
tameshi-agents reports show latest
```

Specify the type when necessary:

```bash
tameshi-agents reports show latest --type analysis
```

### Export a report

Analysis and orchestration reports support four formats:

- JSON
- HTML
- TXT
- CSV

For example:

```bash
tameshi-agents reports export REPORT_ID \
  --type orchestration \
  --format html
```

Export an analysis report:

```bash
tameshi-agents reports export REPORT_ID \
  --type analysis \
  --format json \
  --output ./analysis-report.json
```

You can also export an existing report directly from its JSON file:

```bash
tameshi-agents export \
  --report ./path/to/report.json \
  --format html
```

Use `--output` to specify the destination file.

## 4. Compare benchmark results

The `compare` command compares saved benchmark results across providers and models.

Display a comparison:

```bash
tameshi-agents compare
```

Filter by provider or model:

```bash
tameshi-agents compare --provider groq
tameshi-agents compare --model openai/gpt-oss-20b
```

Export comparison results as CSV:

```bash
tameshi-agents compare --export csv
```

Specify an output file:

```bash
tameshi-agents compare \
  --export csv \
  --output ./comparison.csv
```

## 5. Execution behavior

### Benchmark orchestration

For `same-task` and `different-tasks`:

- Each agent gets an independent benchmark execution.
- Each execution receives a unique run ID and workspace.
- Agents execute concurrently up to the configured parallel limit.
- Provider-specific limits control concurrent requests to individual providers.
- Failures are recorded per agent, allowing other agents to continue.
- A combined orchestration report is saved after execution.

### Project analysis

For `run`:

- Each agent receives its own configuration and file scope.
- Agents execute in isolated, read-only workspaces.
- Provider concurrency limits are respected.
- Results are saved per agent.
- A summary report records completed and failed agents.

## 6. Storage structure

The default results directory contains separate locations for different workflows:

```text
runs/
├── RUN_ID/
│   ├── prompt.txt
│   ├── result.json
│   └── workspace/
├── orchestration/
│   └── ORCHESTRATION_ID/
│       └── report.json
└── analysis/
    └── ANALYSIS_ID/
        ├── summary.json
        └── ...
```

Use `--runs-dir` to keep results in a different location.

## Current scope

Tameshi's current multi-agent functionality focuses on concurrent benchmark execution and read-only project analysis.

Collaborative coding, shared writable workspaces, and dependency-driven agent execution are not currently supported by the analysis runner.