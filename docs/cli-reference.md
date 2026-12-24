# CLI Reference

Tameshi provides two command-line interfaces:

- `tameshi` — run benchmarks, experiments, inspect results, and manage benchmark reports.
- `tameshi-agents` — run multiple agents, analyze projects, compare results, and manage agent reports.

Use `--help` on either command or any subcommand to see available options.

## 1. Main CLI: `tameshi`

### General usage

```bash
tameshi [OPTIONS]
```

### Global options

| Option | Description |
|---|---|
| `--version` | Display the installed Tameshi version. |
| `--debug` | Show full error tracebacks for debugging. |
| `--provider PROVIDER` | Select a provider: `groq`, `gemini`, `openai`, `claude`, or `mistral`. |
| `--task TASK` | Select a built-in task ID or custom task directory. |
| `--suite SUITE` | Select a directory containing multiple benchmark tasks. |
| `--model MODEL` | Select the model to use. |
| `--max-tool-calls N` | Set the maximum tool calls per run. Default: 10. Use `0` to disable tools. |
| `--runs-dir PATH` | Set the directory used to store benchmark runs and reports. |
| `--list-models` | List available models for the selected provider. |
| `--usage` | Display historical usage for the selected provider and model. |
| `--archive` | Display the global archive report. |
| `--export FORMAT` | Export archive data as `json`, `html`, `txt`, or `csv`. |
| `--experiment` | Run a baseline/skill/control experiment. |
| `--repetitions N` | Set the number of repetitions per experiment condition. |
| `--parallel N` | Set maximum concurrent experiment runs. Default: 1. |
| `--max-runs N` | Set the maximum total scheduled runs in an experiment. |
| `--provider-limit N` | Limit simultaneous runs for the selected provider. |
| `--skill SKILL` | Select a built-in skill or path to a skill document. |
| `--control CONTROL` | Select a built-in control or path to a control document. |
| `--experiment-details ID` | Display the complete artifact report for an experiment. |
| `--run-details ID` | Display the complete artifact report for an individual run. |
| `--full` | Display complete prompts, responses, and tool arguments. |

### Running a benchmark

Run a benchmark with a selected provider:

```bash
tameshi --provider groq --task hello_world
```

Specify a model:

```bash
tameshi --provider groq --model openai/gpt-oss-20b --task hello_world
```

Set a custom tool-call limit:

```bash
tameshi --provider groq --task hello_world --max-tool-calls 5
```

Use a custom task directory:

```bash
tameshi --provider groq --task ./my-task
```

### Running experiments

Run a controlled experiment:

```bash
tameshi --provider groq --task buggy_calculator --experiment
```

Set repetitions:

```bash
tameshi --provider groq --task buggy_calculator --experiment --repetitions 10
```

Set parallelism:

```bash
tameshi --provider groq --task buggy_calculator --experiment --parallel 3
```

Limit concurrency for a provider:

```bash
tameshi --provider groq --task buggy_calculator --experiment --provider-limit groq=2
```

### Inspecting results

Display saved benchmark details:

```bash
tameshi --run-details RUN_ID
```

Display experiment details:

```bash
tameshi --experiment-details EXPERIMENT_ID
```

Include full artifact details:

```bash
tameshi --run-details RUN_ID --full
```

Display token usage:

```bash
tameshi --usage
```

Display the benchmark archive:

```bash
tameshi --archive
```
## 2. Skill evaluation: `tameshi check-skill`

The `check-skill` command evaluates whether a skill improves an agent's performance compared with a control. It runs a controlled experiment using the existing benchmark and statistical comparison engine.

### General usage

```bash
tameshi check-skill [OPTIONS]
```

### Required options

| Option | Description |
|---|---|
| `--skill SKILL` | Built-in skill name or path to a skill document. |
| `--control CONTROL` | Built-in control name or path to a control document. |
| `--task TASK` | Built-in task ID or custom task directory. |
| `--suite SUITE` | Directory containing multiple benchmark tasks. Mutually exclusive with `--task`. |
| `--provider PROVIDER` | Provider: `groq`, `gemini`, `openai`, `claude`, or `mistral`. |
| `--model MODEL` | Provider model ID. |

### Optional options

| Option | Default | Description |
|---|---:|---|
| `--repetitions N` | 3 | Repetitions per experiment condition. |
| `--parallel N` | 1 | Maximum concurrent experiment runs. |
| `--max-tool-calls N` | 10 | Maximum tool calls per run. Use `0` to disable tools. |
| `--rate-limit` | Disabled | Enable provider request-rate pacing. |
| `--rate-limit-rpm N` | 15 when enabled | Maximum request rate in requests per minute. Requires `--rate-limit`. |
| `--runs-dir PATH` | Default runs directory | Directory used to store experiment results. |

#### Request-rate limiting

Request-rate limiting controls how frequently Tameshi starts provider API requests.

- `--rate-limit` enables request pacing.
- `--rate-limit-rpm N` sets the maximum request rate.
- If enabled without an explicit RPM value, the default is 15 RPM.
- `--rate-limit-rpm` requires `--rate-limit`.
- Rate limiting is disabled by default for `check-skill`.

Tameshi uses a shared, thread-safe limiter across adapter instances for the same provider. This prevents concurrent runs from independently exceeding the configured request-start rate.

API retries are also subject to pacing.

The interval between request starts is calculated as:

\[
\text{Interval (seconds)} = \frac{60}{\text{RPM}}
\]

For example, 15 RPM results in a minimum 4-second interval between request starts, while 5 RPM results in 12 seconds.

Pacing controls request-start frequency; it does not guarantee that provider token-per-minute or daily quotas will not be exceeded.

### Evaluate a skill on one task

```bash
tameshi check-skill \
  --skill ./my-skill/SKILL.md \
  --control python-reference \
  --task buggy_calculator \
  --provider groq \
  --model openai/gpt-oss-20b
```

### Evaluate a skill across a task suite

```bash
tameshi check-skill \
  --skill ./my-skill/SKILL.md \
  --control python-reference \
  --suite ./my-suite \
  --provider groq \
  --model openai/gpt-oss-20b \
  --repetitions 3 \
  --parallel 2
```

### Enable request-rate limiting

```bash
tameshi check-skill \
  --skill ./my-skill/SKILL.md \
  --control python-reference \
  --suite ./my-suite \
  --provider groq \
  --model openai/gpt-oss-20b \
  --rate-limit \
  --rate-limit-rpm 5
```

### Understanding the verdict

The primary comparison is **skill vs control**. The command also uses the existing experiment pipeline, which records baseline results and statistical comparisons.

| Verdict | Meaning |
|---|---|
| `HELPED` | The skill produced a statistically supported improvement over the control. |
| `HURT` | The skill produced a statistically supported decrease in performance. |
| `INCONCLUSIVE` | Available evidence does not establish improvement or deterioration. |

The statistical engine requires at least 10 contributing tasks for bootstrap inference. A single-task evaluation can run, but its statistical verdict will normally be inconclusive.

### Exit codes

| Exit code | Meaning |
|---:|---|
| `0` | Experiment completed and the primary comparison verdict is `HELPED`. |
| `1` | Experiment failed, comparison unavailable, inference insufficient, or verdict is `HURT` or `INCONCLUSIVE`. |
| `2` | Invalid command-line arguments. |

The nonzero exit status makes the command suitable for automated quality gates in CI pipelines.

See [Statistical Comparison Methodology](statistical-methodology.md) for details about paired observations, bootstrap confidence intervals, and inference limitations.

## 2. Benchmark report management

The `reports` subcommand provides report discovery, inspection, and export.

```bash
tameshi reports COMMAND
```

### List reports

```bash
tameshi reports list
```

Filter by report type:

```bash
tameshi reports list --type benchmark_run
tameshi reports list --type benchmark_experiment
```

Use a custom results directory:

```bash
tameshi reports list --runs-dir ./my-runs
```

### Show a report

```bash
tameshi reports show REPORT_ID
```

Specify the report type when necessary:

```bash
tameshi reports show REPORT_ID --type benchmark_run
tameshi reports show EXPERIMENT_ID --type benchmark_experiment
```

Display full artifact details:

```bash
tameshi reports show REPORT_ID --full
```

Display an experiment audit without individual run details:

```bash
tameshi reports show EXPERIMENT_ID --summary-only
```

The `show` command supports individual benchmark runs and experiments.

#### Statistical comparison results

Experiment reports include two statistical comparisons:

- **Skill vs control** — the primary comparison.
- **Skill vs baseline** — the secondary comparison.

When sufficient evidence is available, results include:

- Estimated effect in percentage points.
- A 95% confidence interval.
- A verdict: `helped`, `hurt`, or `inconclusive`.
- Matched-pair coverage and contributing tasks.
- Excluded observations and their reasons.

The comparison uses paired task/repetition observations and hierarchical paired bootstrap inference. Missing, invalid, duplicate, and infrastructure-failed observations are accounted for rather than automatically treated as failures.

A comparison may be inconclusive when there are no valid matched pairs, insufficient contributing tasks, or a confidence interval that includes zero.

See [Statistical Comparison Methodology](statistical-methodology.md) for the detailed method, assumptions, and limitations.

### Export reports

Export an individual benchmark run:

```bash
tameshi reports export RUN_ID --type benchmark_run --format json
```

Export an experiment:

```bash
tameshi reports export EXPERIMENT_ID --type benchmark_experiment --format json
```

Export the benchmark archive:

```bash
tameshi reports export --type archive --format html
```

Export comparison results:

```bash
tameshi reports export --type comparison --format csv
```

Supported formats depend on the report type:

| Report type | Supported formats |
|---|---|
| `benchmark_run` | JSON, HTML, TXT, CSV |
| `benchmark_experiment` | JSON, HTML, TXT, CSV |
| `archive` | JSON, HTML, TXT, CSV |
| `comparison` | CSV |

Benchmark experiment exports include statistical comparison results when available.

Specify an output path:

```bash
tameshi reports export --type archive --format html --output archive.html
```

Use `--runs-dir PATH` to select a custom results directory.

## 3. Multi-agent CLI: `tameshi-agents`

### General usage

```bash
tameshi-agents COMMAND
```

Available commands:

| Command | Description |
|---|---|
| `init` | Generate a starter agent configuration. |
| `same-task` | Run multiple agents against the same task. |
| `different-tasks` | Assign different tasks to different agents. |
| `run` | Run a multi-agent project analysis from a JSON manifest. |
| `compare` | Compare saved benchmark results. |
| `reports` | List, inspect, and export analysis and orchestration reports. |
| `export` | Export an existing orchestration report JSON file. |

Use `--debug` to enable debug output.

### Initialize a configuration

Generate a starter manifest:

```bash
tameshi-agents init
```

Choose an output path:

```bash
tameshi-agents init --output agents.json
```

Overwrite an existing configuration:

```bash
tameshi-agents init --output agents.json --force
```

### Run the same task with multiple agents

```bash
tameshi-agents same-task \
  --task hello_world \
  --agent groq:openai/gpt-oss-20b \
  --agent gemini:gemini-3.1-flash-lite
```

The `--agent` option can be repeated.

| Option | Description |
|---|---|
| `--task TASK` | Required task ID or custom task directory. |
| `--agent PROVIDER:MODEL` | Required agent configuration; repeat for additional agents. |
| `--parallel N` | Maximum concurrently running agents. Default: 3. |
| `--max-tool-calls N` | Maximum tool calls per agent. Default: 10. |
| `--runs-dir PATH` | Directory for benchmark results. |
| `--provider-limit PROVIDER=LIMIT` | Provider-specific concurrency limit; repeatable. |

Example with execution limits:

```bash
tameshi-agents same-task \
  --task buggy_calculator \
  --agent groq:openai/gpt-oss-20b \
  --agent gemini:gemini-3.1-flash-lite \
  --parallel 2 \
  --max-tool-calls 10 \
  --provider-limit groq=1
```

### Assign different tasks to agents

```bash
tameshi-agents different-tasks \
  --assignment groq:openai/gpt-oss-20b:hello_world \
  --assignment gemini:gemini-3.1-flash-lite:buggy_calculator
```

The `--assignment` option can be repeated.

| Option | Description |
|---|---|
| `--assignment PROVIDER:MODEL:TASK` | Required agent assignment; repeat for additional agents. |
| `--parallel N` | Maximum concurrently running agents. Default: 3. |
| `--max-tool-calls N` | Maximum tool calls per agent. Default: 10. |
| `--runs-dir PATH` | Directory for benchmark results. |
| `--provider-limit PROVIDER=LIMIT` | Provider-specific concurrency limit; repeatable. |

### Run project analysis

Run agents defined in a JSON analysis manifest:

```bash
tameshi-agents run --config agents.json
```

| Option | Description |
|---|---|
| `--config PATH` | Required path to the JSON analysis manifest. |
| `--runs-dir PATH` | Directory for analysis results. |
| `--provider-limit PROVIDER=LIMIT` | Provider-specific concurrency limit; repeatable. |

The analysis workflow uses the manifest to define the project, agents, files, tasks, and execution settings. It is a read-only analysis workflow rather than a benchmark task execution workflow.

See [Orchestration](orchestration.md) for the manifest structure and execution details.

### Compare benchmark results

Display comparison results:

```bash
tameshi-agents compare
```

Filter by provider or model:

```bash
tameshi-agents compare --provider groq
tameshi-agents compare --model openai/gpt-oss-20b
```

Export comparison results:

```bash
tameshi-agents compare --export csv
```

Choose an output path:

```bash
tameshi-agents compare --export csv --output comparison.csv
```

| Option | Description |
|---|---|
| `--export csv` | Export comparison results as CSV. |
| `--output PATH` | Optional CSV output path. |
| `--provider PROVIDER` | Filter results by provider. |
| `--model MODEL` | Filter results by model. |
| `--runs-dir PATH` | Directory containing benchmark results. |

## 4. Agent report management

The `tameshi-agents reports` subcommand manages analysis and orchestration reports.

```bash
tameshi-agents reports COMMAND
```

### List reports

```bash
tameshi-agents reports list
```

Filter by type:

```bash
tameshi-agents reports list --type analysis
tameshi-agents reports list --type orchestration
```

Use a custom results directory:

```bash
tameshi-agents reports list --runs-dir ./my-runs
```

### Show a report

Show a specific report:

```bash
tameshi-agents reports show REPORT_ID
```

Show the latest report:

```bash
tameshi-agents reports show latest
```

Specify the report type:

```bash
tameshi-agents reports show REPORT_ID --type analysis
```

### Export a report

Export a report as JSON, HTML, TXT, or CSV:

```bash
tameshi-agents reports export REPORT_ID --format html
```

Export the latest report:

```bash
tameshi-agents reports export latest --format json
```

Specify the report type:

```bash
tameshi-agents reports export REPORT_ID --type orchestration --format csv
```

Choose an output path:

```bash
tameshi-agents reports export REPORT_ID --format html --output report.html
```

All three report operations accept `--runs-dir PATH`. The `show` and `export` commands also accept `--type analysis` or `--type orchestration`.

### Export an existing report file

The top-level `export` command exports an existing orchestration report JSON file:

```bash
tameshi-agents export --report report.json --format html
```

Specify an output path:

```bash
tameshi-agents export \
  --report report.json \
  --format csv \
  --output report.csv
```

| Option | Description |
|---|---|
| `--report PATH` | Required path to an existing orchestration report JSON file. |
| `--format FORMAT` | Required: `json`, `html`, `txt`, or `csv`. |
| `--output PATH` | Optional output file path. |

## 5. Storage and defaults

By default, Tameshi stores run data in the platform's application data directory:

- Linux: `$XDG_DATA_HOME/tameshi/runs`, falling back to `~/.local/share/tameshi/runs`.
- macOS: `~/Library/Application Support/tameshi/runs`.
- Windows: `%LOCALAPPDATA%/tameshi/runs`.

Use `--runs-dir` to override the default location for commands that support it.

## 6. Getting help

Display general help:

```bash
tameshi --help
tameshi-agents --help
```

Display command-specific help:

```bash
tameshi reports --help
tameshi reports list --help
tameshi reports show --help
tameshi reports export --help

tameshi-agents same-task --help
tameshi-agents different-tasks --help
tameshi-agents run --help
tameshi-agents reports --help
```

For installation and first-run instructions, see [Getting Started](getting-started.md). For provider configuration, see [Providers](providers.md). For benchmark and orchestration workflows, see [Benchmarking](benchmarking.md) and [Orchestration](orchestration.md).
