# Benchmarking

Tameshi evaluates AI agents by assigning them tasks, observing their execution, and running automated tests against their results.

It supports individual benchmark runs and controlled experiments that compare different agent contexts.

## Single Benchmark Runs

A single benchmark evaluates an agent on one task.

```bash
tameshi --provider groq --model openai/gpt-oss-20b --task hello_world
```

The command:

1. Loads the selected benchmark task.
2. Initializes the chosen provider and model.
3. Gives the agent access to its available tools.
4. Executes the task in an isolated run workspace.
5. Evaluates the resulting workspace using the task's evaluator.
6. Saves the execution and evaluation results.

### Choosing a Task

Use `--task` to select a built-in task or provide a path to a custom task directory.

```bash
tameshi --provider groq --task hello_world
```

You can also provide a custom task directory:

```bash
tameshi --provider groq --task ./my-custom-task
```

### Limiting Tool Calls

By default, an agent can make up to 10 tool calls per run.

```bash
tameshi --provider groq --task hello_world --max-tool-calls 5
```

Set the limit to `0` to disable tools:

```bash
tameshi --provider groq --task hello_world --max-tool-calls 0
```

## Controlled Experiments

Tameshi can compare three experimental conditions:

| Condition | Context |
|---|---|
| Baseline | Task instructions without an additional skill or control document |
| Skill | Task instructions with the selected skill |
| Control | Task instructions with the selected control document |

This helps investigate whether a particular skill improves agent performance compared with both an unmodified baseline and an alternative context.

### Running an Experiment

Experiments require both a skill and a control document.

```bash
tameshi \
  --provider groq \
  --model openai/gpt-oss-20b \
  --task hello_world \
  --experiment \
  --skill python \
  --control python
```

The skill and control arguments accept built-in names or paths to documents.

### Repetitions

Each condition is repeated five times by default.

```bash
tameshi --provider groq \
  --task hello_world \
  --experiment \
  --skill python \
  --control python \
  --repetitions 10
```

This produces 30 runs: 10 repetitions for each of the three conditions.

Condition execution order is randomized within each repetition to reduce systematic ordering effects. The default random seed is `42`.

### Parallel Execution

Experiments run sequentially by default.

Use `--parallel` to configure the maximum number of concurrent runs:

```bash
tameshi --provider groq \
  --task hello_world \
  --experiment \
  --skill python \
  --control python \
  --repetitions 10 \
  --parallel 3
```

Use `--provider-limit` to restrict simultaneous runs for the selected provider:

```bash
tameshi --provider groq \
  --task hello_world \
  --experiment \
  --skill python \
  --control python \
  --parallel 4 \
  --provider-limit 2
```

This allows multiple workers while limiting concurrent requests to a provider.

## Understanding the Metrics

Tameshi distinguishes agent execution from task evaluation.

| Metric | Meaning |
|---|---|
| Execution successes | Runs where the agent completed execution successfully |
| Execution failures | Runs where agent execution failed |
| Evaluated runs | Successful executions with an evaluation result |
| Evaluation passed | Evaluated runs that passed the task tests |
| Evaluation failed | Evaluated runs that failed the task tests |
| Execution success rate | Successful executions divided by total runs |
| Coding pass rate | Passed evaluations divided by evaluated runs |
| End-to-end success rate | Runs with successful execution and passing evaluation divided by total runs |
| Total tokens | Sum of recorded token usage |

**Important distinction:** an agent can execute successfully but still fail the task's tests. Tameshi therefore reports execution success and evaluation success separately.

Failure categories are also recorded when available.

## Live Experiment Dashboard

Experiments display a live terminal dashboard with:

- Overall experiment progress.
- Worker activity and execution history.
- Per-condition execution and evaluation metrics.
- End-to-end success rates.
- Token usage.
- Recent errors and failure categories.

The dashboard adapts to terminal width, displaying its summary beside or below the worker activity.

## Experiment Artifacts

Tameshi saves experiment data under the configured runs directory:

```text
runs/
└── experiments/
    └── EXPERIMENT_ID/
        ├── experiment_manifest.json
        ├── experiment.json
        └── runs/
            └── ...
```

The manifest records:

- Experiment ID and status.
- Task, provider, and model.
- Number of repetitions and random seed.
- Selected conditions.
- Skill and control file paths and SHA-256 hashes.
- Execution order and run IDs.

The experiment record contains the aggregated metrics and individual run results, including execution status, evaluation outcome, and failure category.

## Inspecting Results

List saved reports:

```bash
tameshi reports list
```

Filter for experiments:

```bash
tameshi reports list --type benchmark_experiment
```

Inspect a particular experiment:

```bash
tameshi reports show EXPERIMENT_ID
```

Display complete artifact details:

```bash
tameshi reports show EXPERIMENT_ID --full
```

## Exporting Results

Export an individual experiment as JSON:

```bash
tameshi reports export EXPERIMENT_ID \
  --type benchmark_experiment \
  --format json
```

For archive-wide reports, see the [Reports Guide](reports.md).

## Next Steps

- [Getting Started](getting-started.md)
- [Providers](providers.md)
- [Skills and Controls](skills-and-controls.md)
- [Reports](reports.md)