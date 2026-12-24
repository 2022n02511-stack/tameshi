<p align="center">
  <img src="assets/tameshi-logo.svg" alt="Tameshi logo" width="220">
</p>

# Tameshi

[![PyPI version](https://img.shields.io/pypi/v/tameshi)](https://pypi.org/project/tameshi/)
[![Python](https://img.shields.io/pypi/pyversions/tameshi)](https://pypi.org/project/tameshi/)
[![GitHub stars](https://img.shields.io/github/stars/2022n02511-stack/tameshi)](https://github.com/2022n02511-stack/tameshi/stargazers)

**A benchmark and evaluation framework for AI agents.**

Tameshi is a Python framework for benchmarking, evaluating, and orchestrating AI agents. It runs agents against repeatable coding tasks, evaluates their work using automated tests, and records execution artifacts and usage metrics.

It supports multiple model providers and provides tools for comparing agent performance, evaluating skills and controls, running multiple agents concurrently, and analyzing codebases.

## Features

- **Multi-provider support:** Groq, Google Gemini, OpenAI, Anthropic Claude, and Mistral.
- **Automated evaluation:** Run task-specific pytest tests against an agent's output.
- **Tool-call limits:** Configure the maximum number of tool calls an agent can make per run.
- **Experiments:** Compare baseline, skill-assisted, and control-assisted agent runs across multiple repetitions.
- **Multi-agent orchestration:** Run multiple agents concurrently against the same task or assign different tasks to different agents.
- **Multi-agent analysis:** Coordinate multiple read-only agents to analyze different parts of a project.
- **Generalized agent manifests:** Define reusable agent configurations, roles, permissions, workspace modes, and dependencies.
- **Run archives:** Keep execution results and artifacts for later inspection.
- **Reports:** Discover, view, and export benchmark, orchestration, and analysis reports.
- **Exports:** Export supported reports as JSON, HTML, CSV, or plain text.
- **Bundled examples:** Get started with included benchmark tasks, skills, controls, and agent configuration examples.

## Requirements

- Python 3.10 or later
- An API key for at least one supported provider

## Screenshots

### Agent Terminal Dashboard
Monitor multi-agent execution, provider activity, and task progress directly in the terminal.

![Tameshi agent dashboard](assets/screenshots/agent-dashboard.png)

### Benchmark Report
Review benchmark results, success rates, and agent performance across evaluation runs.

![Tameshi benchmark report](assets/screenshots/benchmark-report.png)

### Provider Usage
Inspect token usage and model-specific consumption for individual providers.

![Tameshi provider usage](assets/screenshots/provider-usage.png)

## Installation

Install Tameshi from PyPI:

```bash
python -m pip install tameshi
```

To install from the source repository:

```bash
git clone https://github.com/2022n02511-stack/tameshi.git
cd tameshi
python -m pip install .
```

For development, install in editable mode:

```bash
python -m pip install -e .
```

This provides two command-line tools:

- `tameshi` — benchmarking, experiments, evaluation, and benchmark reports.
- `tameshi-agents` — multi-agent orchestration, analysis, comparison, and report management.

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

# Part I: Benchmarking with `tameshi`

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

Tameshi provides a repeated experiment suite for evaluating the effect of skills and controls on AI agent performance.

### Experiment conditions

Each experiment can evaluate three conditions:

- **Baseline:** The agent runs without an additional skill or control document.
- **Skill:** The agent runs with the supplied skill document.
- **Control:** The agent runs with the supplied control document.

Experiments support multiple tasks and repeated trials, allowing comparisons across different task types rather than relying on a single execution.

### Run an experiment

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

Each experiment records its configuration, execution order, run identifiers, individual results, and summary artifacts. This makes experiment results auditable and reproducible.

### Run a multi-task suite

Tameshi can run a controlled experiment across multiple benchmark tasks using a suite directory.

A suite contains one subdirectory per task:

```text
my-suite/
├── hello_world/
│   ├── task.json
│   ├── setup/
│   └── tests/
├── buggy_calculator/
│   ├── task.json
│   ├── setup/
│   └── tests/
└── transaction_processor/
    ├── task.json
    ├── setup/
    └── tests/
```

Run the suite as an experiment:

```bash
tameshi \
  --provider groq \
  --model YOUR_MODEL_ID \
  --experiment \
  --suite ./my-suite \
  --skill path/to/SKILL.md \
  --control path/to/control.md \
  --repetitions 5
```

The suite loader discovers task directories and records task metadata and file hashes for experiment reproducibility.

Use `--max-runs` to limit the total number of scheduled runs:

```bash
tameshi \
  --provider groq \
  --model YOUR_MODEL_ID \
  --experiment \
  --suite ./my-suite \
  --skill path/to/SKILL.md \
  --control path/to/control.md \
  --max-runs 30
```

`--suite` requires `--experiment` and cannot be combined with `--task`.

## Statistical comparison engine

Tameshi includes a paired statistical comparison engine for analyzing experiment results.

Rather than comparing unrelated aggregate success rates, it matches observations by task and repetition across experimental conditions.

### Comparisons

The engine performs two comparisons:

- **Skill vs. Control:** The primary comparison, measuring the effect of adding the skill relative to the control condition.
- **Skill vs. Baseline:** The secondary comparison, measuring the effect of adding the skill relative to the baseline condition.

### Statistical methodology

The comparison engine uses a hierarchical paired bootstrap:

1. Matches valid observations by task and repetition.
2. Calculates paired differences in end-to-end success.
3. Resamples tasks, followed by paired repetitions within each sampled task.
4. Calculates confidence intervals for the estimated effect.

The default statistical configuration uses:

- 95% confidence intervals.
- 10,000 bootstrap resamples.
- Tasks as the sampling unit.
- Equal weighting across tasks.
- Effects reported in percentage points.

### Interpreting results

Experiment reports include:

- **Effect size:** Estimated difference in success rate, expressed in percentage points.
- **Confidence interval:** Bootstrap interval around the estimated effect.
- **Verdict:** Statistical interpretation of the comparison.
- **Matched pairs:** Number of valid task-repetition pairs.
- **Pair coverage:** Proportion of scheduled pairs successfully matched.
- **Exclusions:** Reasons observations could not be included in the comparison.

Comparisons with insufficient matched observations are reported as inconclusive. Missing or invalid observations are not silently treated as failures.

The comparison verdict is based on the 95% confidence interval:

- **Helped:** The entire interval is above zero.
- **Hurt:** The entire interval is below zero.
- **Inconclusive:** The interval includes zero, or the available observations are insufficient.

At least 10 contributing tasks are required to produce an inferential confidence interval. With fewer than 10 tasks, Tameshi can report the estimated effect but does not produce an inferential confidence interval.

If no valid matched pairs are available, the effect and confidence interval are unavailable.

### Statistical reporting scope

Statistical comparisons are calculated independently for each experiment. Tameshi does not pool unrelated experiments into a single statistical verdict.

The global archive provides descriptive aggregate statistics, while individual experiment reports and exports retain their own statistical comparisons.

## Automated skill checks

Tameshi includes `check-skill`, a command for evaluating whether a skill improves an agent's performance compared with a control.

It runs an experiment, performs the statistical comparison, and returns a verdict:

- **HELPED** — evidence that the skill improves performance.
- **HURT** — evidence that the skill reduces performance.
- **INCONCLUSIVE** — insufficient evidence to establish an effect.

### Example

```bash
tameshi check-skill \
  --skill ./skills/my-skill \
  --control ./controls/my-control \
  --suite ./tasks \
  --provider groq \
  --model openai/gpt-oss-20b \
  --repetitions 3
```

You can also evaluate a single task using `--task` instead of `--suite`.

The command uses the skill-versus-control comparison as its primary measure. Statistical inference requires at least 10 contributing tasks; smaller evaluations can run but may produce an inconclusive result.

### Using it in CI

The command is suitable for automation in GitHub Actions and other CI systems. Configure your provider API key as a CI secret, then invoke `tameshi check-skill` in your workflow.

See the [GitHub Actions workflow example](docs/examples/check-skill.yml) for a ready-to-adapt configuration.

A successful exit code (`0`) means the experiment completed and the statistical comparison supports **HELPED**. A hurt, inconclusive, or unavailable result returns a non-zero exit code, allowing CI to flag the evaluation.

See the [CLI reference](docs/cli-reference.md) for all options and exit-code details.

### Request-rate limiting

Tameshi supports optional request-rate limiting to help manage provider API quotas during experiments.

Use `--rate-limit` to enable pacing. The default is 15 requests per minute; customize it with `--rate-limit-rpm N`. For example:

```bash
tameshi check-skill \
  --skill ./skills/my-skill \
  --control ./controls/my-control \
  --suite ./tasks \
  --provider groq \
  --model openai/gpt-oss-20b \
  --rate-limit \
  --rate-limit-rpm 5
```

Rate limiting is disabled by default for `check-skill`. See the [provider documentation](docs/providers.md) for details.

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

### List benchmark reports

List available benchmark runs and experiments:

```bash
tameshi reports list
```

Filter by report type:

```bash
tameshi reports list --type benchmark_run
tameshi reports list --type benchmark_experiment
```

### Show a benchmark report

Show a run or experiment report:

```bash
tameshi reports show RUN_ID
tameshi reports show EXPERIMENT_ID --type benchmark_experiment
```

Use `--full` to include full artifact details:

```bash
tameshi reports show RUN_ID --full
```

### Export individual reports

Export a benchmark run or experiment in JSON, HTML, plain text, or CSV:

```bash
tameshi reports export RUN_ID --type benchmark_run --format json
tameshi reports export EXPERIMENT_ID --type benchmark_experiment --format html
```

Specify an output path with `--output`:

```bash
tameshi reports export RUN_ID --type benchmark_run --format csv --output run.csv
```

### Export archive and comparison reports

Export all benchmark archive data:

```bash
tameshi reports export --type archive --format json
tameshi reports export --type archive --format html
tameshi reports export --type archive --format txt
tameshi reports export --type archive --format csv
```

Export comparison results as CSV:

```bash
tameshi reports export --type comparison --format csv
```

Use `--runs-dir` to select a non-default archive directory.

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

View an experiment audit without listing individual run details:

```bash
tameshi reports show EXPERIMENT_ID \
  --type benchmark_experiment \
  --summary-only
```

This provides a compact experiment-level view, including its configuration, condition summaries, and statistical comparison.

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
- `description`: Short task description.
- `prompt`: Instructions provided to the agent.
- `setup_dir`: Directory containing starter files copied into the task workspace.
- `tests_dir`: Directory containing pytest evaluation tests.
- `timeout_seconds`: Evaluation timeout in seconds.

Run your task with:

```bash
tameshi --provider groq --model YOUR_MODEL_ID --task ./my-task
```

The evaluator uses the task's tests to check the agent's work.

# Part II: Multi-agent systems with `tameshi-agents`

The `tameshi-agents` command provides workflows for running and comparing multiple AI agents.

It supports concurrent execution, provider-specific concurrency limits, task assignment, read-only multi-file analysis, report management, and report exports.

## Initialize an agent configuration

Generate a starter configuration:

```bash
tameshi-agents init
```

This creates `agents.json` in the current directory using the bundled example manifest.

Choose a different output path:

```bash
tameshi-agents init --output config/agents.json
```

Use `--force` to overwrite an existing configuration:

```bash
tameshi-agents init --force
```

## Run multiple agents against the same task

Use `same-task` to evaluate multiple provider/model combinations against one task.

```bash
tameshi-agents same-task \
  --task hello_world \
  --agent groq:YOUR_MODEL_ID \
  --agent gemini:YOUR_MODEL_ID
```

You can add more agents by repeating `--agent`.

Configure the maximum number of concurrently running agents:

```bash
tameshi-agents same-task \
  --task hello_world \
  --agent groq:YOUR_MODEL_ID \
  --agent gemini:YOUR_MODEL_ID \
  --parallel 2
```

Configure the maximum number of tool calls per agent:

```bash
tameshi-agents same-task \
  --task hello_world \
  --agent groq:YOUR_MODEL_ID \
  --max-tool-calls 10
```

Limit concurrent requests to a particular provider:

```bash
tameshi-agents same-task \
  --task hello_world \
  --agent groq:YOUR_MODEL_ID \
  --agent groq:ANOTHER_MODEL_ID \
  --provider-limit groq=1
```

The `--provider-limit` option can be repeated for different providers.

You can also provide a custom task directory:

```bash
tameshi-agents same-task \
  --task ./my-task \
  --agent groq:YOUR_MODEL_ID
```

## Assign different tasks to different agents

Use `different-tasks` when each agent should work on a separate task.

Each assignment follows the format `PROVIDER:MODEL:TASK`.

```bash
tameshi-agents different-tasks \
  --assignment groq:YOUR_MODEL_ID:hello_world \
  --assignment gemini:YOUR_MODEL_ID:buggy_calculator
```

Control concurrency:

```bash
tameshi-agents different-tasks \
  --assignment groq:YOUR_MODEL_ID:hello_world \
  --assignment gemini:YOUR_MODEL_ID:buggy_calculator \
  --parallel 2
```

You can also configure tool-call budgets and provider-specific concurrency limits:

```bash
tameshi-agents different-tasks \
  --assignment groq:YOUR_MODEL_ID:hello_world \
  --assignment groq:ANOTHER_MODEL_ID:buggy_calculator \
  --max-tool-calls 15 \
  --provider-limit groq=1
```

## Agent manifest configuration

Tameshi separates generic agent configuration from the execution workflow that consumes it.

The shared manifest layer defines:

- `AgentManifest`: Project-level configuration, execution settings, shared files, and agent definitions.
- `AgentSpec`: Individual agent configuration, including its provider, model, task, role, permissions, workspace mode, assigned files, and dependencies.

The generic loader validates manifest structure, agent identifiers, paths, permissions, workspace modes, provider limits, and dependency relationships. It also rejects duplicate, unknown, self-referencing, and circular dependencies.

### Manifest example

The following example uses the same structure generated by `tameshi-agents init`:

```json
{
  "version": 1,
  "project_root": ".",
  "execution": {
    "parallel": 3,
    "provider_limits": {
      "groq": 2
    }
  },
  "shared_files": [],
  "agents": [
    {
      "id": "code-reviewer",
      "provider": "groq",
      "model": "YOUR_MODEL_ID",
      "role": "reviewer",
      "task": "Review the project files for bugs, correctness issues, and potential improvements.",
      "permissions": "read_only",
      "workspace": {
        "mode": "isolated"
      },
      "files": ["."]
    }
  ]
}
```

### Top-level manifest fields

| Field | Description |
|---|---|
| `version` | Manifest schema version. Currently `1`. |
| `project_root` | Project directory, resolved relative to the manifest file. Defaults to `"."`. |
| `execution.parallel` | Maximum number of concurrently running agents. Defaults to `3`. |
| `execution.provider_limits` | Optional per-provider concurrency limits. Each limit must be a positive integer. |
| `shared_files` | Optional list of project-relative files or directories available as shared context. |
| `agents` | Non-empty list of agent definitions. |

### Agent fields

| Field | Description |
|---|---|
| `id` | Unique agent identifier and safe directory name. |
| `provider` | Provider identifier, normalized to lowercase. |
| `model` | Model identifier for the selected provider. |
| `role` | Agent role, such as `analyst` or `reviewer`. Defaults to `analyst`. |
| `task` | Instructions describing the agent's responsibility. |
| `permissions` | `read_only` or `read_write`. Defaults to `read_only`. |
| `workspace.mode` | `isolated` or `shared`. Defaults to `isolated`. |
| `files` | Non-empty list of project-relative files or directories assigned to the agent. |
| `depends_on` | Optional list of other agent IDs representing dependencies. Defaults to an empty list. |

Paths must resolve within the configured project root and refer to existing files or directories.

### Current analysis runner limitations

The generic manifest configuration supports more than the current analysis execution workflow.

At present, `tameshi-agents run` supports:

- `read_only` permissions only.
- `isolated` workspaces only.
- No dependency-based execution.

Although the generic manifest loader accepts `read_write`, `shared`, and valid dependency definitions, the analysis runner rejects these configurations until the corresponding execution capabilities are implemented.

This separation allows the shared configuration model to evolve without prematurely enabling execution modes that are not yet supported.

## Read-only multi-agent project analysis

The `run` command executes multiple agents against a project using a JSON manifest.

Agents can analyze separate files or shared project context. This workflow is designed for read-only analysis rather than coordinated code modification.

Start an analysis run:

```bash
tameshi-agents run --config agents.json
```

Choose a custom results directory:

```bash
tameshi-agents run \
  --config agents.json \
  --runs-dir ./analysis-runs
```

Set provider-specific concurrency limits:

```bash
tameshi-agents run \
  --config agents.json \
  --provider-limit groq=2 \
  --provider-limit gemini=1
```

The analysis workflow records individual agent results and a run-level summary. Runs can complete successfully, partially, or fail depending on agent execution outcomes.

## Compare benchmark results

Use `compare` to compare benchmark results across providers and models.

```bash
tameshi-agents compare
```

Filter by provider or model:

```bash
tameshi-agents compare --provider groq
tameshi-agents compare --model YOUR_MODEL_ID
```

Use a custom runs directory:

```bash
tameshi-agents compare --runs-dir ./my-runs
```

Export comparison results as CSV:

```bash
tameshi-agents compare --export csv
```

Choose an output file:

```bash
tameshi-agents compare --export csv --output comparison.csv
```

## Manage agent reports

Tameshi provides report discovery, viewing, and export commands for saved analysis and orchestration reports.

List available reports:

```bash
tameshi-agents reports list
```

Filter by report type:

```bash
tameshi-agents reports list --type analysis
tameshi-agents reports list --type orchestration
```

View a specific report:

```bash
tameshi-agents reports show REPORT_ID
```

View the latest report:

```bash
tameshi-agents reports show latest --type analysis
```

Export a saved report:

```bash
tameshi-agents reports export REPORT_ID --type analysis
```

The report export workflow supports JSON, HTML, CSV, and plain text formats.

## Export orchestration reports

Export an existing orchestration report using its JSON report path.

JSON:

```bash
tameshi-agents export \
  --report path/to/report.json \
  --format json
```

HTML:

```bash
tameshi-agents export \
  --report path/to/report.json \
  --format html
```

Plain text:

```bash
tameshi-agents export \
  --report path/to/report.json \
  --format txt
```

CSV:

```bash
tameshi-agents export \
  --report path/to/report.json \
  --format csv
```

Specify a custom output path:

```bash
tameshi-agents export \
  --report path/to/report.json \
  --format html \
  --output reports/orchestration.html
```

## Multi-agent run storage

By default, agent execution and analysis results are stored under Tameshi's application data directory.

You can override the results directory using `--runs-dir` on supported commands:

```bash
tameshi-agents same-task \
  --task hello_world \
  --agent groq:YOUR_MODEL_ID \
  --runs-dir ./agent-runs
```

# Development

Install the project in editable mode:

```bash
python -m pip install -e .
```

Run the test suite:

```bash
python -m pytest
```

Provider adapter tests use mocked SDK calls, so the test suite does not require live provider API keys.

## Development context

See [CONTEXT.md](CONTEXT.md) for project architecture, design decisions,
implementation history, development conventions, and outstanding work.

# CLI reference

## `tameshi`

```bash
tameshi --help
```

| Option | Description |
|---|---|
| `--version` | Display the installed version |
| `--provider` | Select a provider |
| `--task` | Select a built-in task or custom task directory |
| `--model` | Select a model ID |
| `--max-tool-calls` | Set the maximum agent tool calls per run |
| `--runs-dir` | Override the run storage directory |
| `--list-models` | List models available to the selected provider |
| `--usage` | Display historical usage |
| `--archive` | Display the global archive |
| `--export` | Export the archive in a supported format |
| `--experiment` | Run a baseline/skill/control experiment |
| `--repetitions` | Set repetitions per experiment condition |
| `--skill` | Path to a skill document |
| `--control` | Path to a control document |
| `--experiment-details` | Inspect an experiment's artifacts |
| `--run-details` | Inspect an individual run's artifacts |
| `--full` | Include full prompts, responses, and tool arguments in artifact reports |
| `--suite` | Directory containing multiple benchmark tasks for an experiment |
| `--parallel` | Maximum number of concurrently executing runs |
| `--max-runs` | Maximum total number of scheduled experiment runs |
| `--provider-limit` | Maximum simultaneous runs for the selected provider |

## `tameshi-agents`

```bash
tameshi-agents --help
```

| Command | Description |
|---|---|
| `init` | Create a starter agent configuration |
| `same-task` | Run multiple agents against the same task |
| `different-tasks` | Assign a different task to each agent |
| `run` | Run read-only multi-file agent analysis from a JSON manifest |
| `compare` | Compare benchmark results across providers and models |
| `reports` | Discover, list, view, and export saved agent reports |
| `export` | Export an existing orchestration report |

### Common `tameshi-agents` options

| Option | Description |
|---|---|
| `--parallel` | Maximum number of concurrently running agents |
| `--max-tool-calls` | Maximum tool calls allowed per agent |
| `--runs-dir` | Set the directory for execution or analysis results |
| `--provider-limit` | Limit concurrent agents for a provider; can be repeated |
| `--output` | Set an output path for configuration, comparison, or report exports |
| `--format` | Select an orchestration report export format |

For more details, see:

- [Benchmarking guide](docs/benchmarking.md)
- [Reports guide](docs/reports.md)
- [Statistical methodology](docs/statistical-methodology.md)
- [CLI reference](docs/cli-reference.md)

# License

Tameshi is released under the [MIT License](LICENSE).