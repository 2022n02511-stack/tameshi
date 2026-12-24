# Benchmarking

Tameshi evaluates AI agents by assigning them tasks, observing their execution, and running automated tests against their results.

It supports individual benchmark runs, controlled experiments, and multi-task experiment suites.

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

Tameshi compares three experimental conditions:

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

This produces 30 scheduled runs: 10 repetitions for each of the three conditions.

Condition execution order is randomized within each repetition to reduce systematic ordering effects. The default random seed is `42`.

### Multi-task Experiment Suites

Use `--suite` to run a controlled experiment across multiple benchmark tasks.

A suite is a directory containing individual task directories:

```text
my-suite/
├── task-one/
│   ├── task.json
│   └── ...
├── task-two/
│   ├── task.json
│   └── ...
└── task-three/
    ├── task.json
    └── ...
```

Each task directory must contain a valid Tameshi benchmark task.

Run a suite experiment:

```bash
tameshi \
  --provider groq \
  --model openai/gpt-oss-20b \
  --suite ./my-suite \
  --experiment \
  --skill python \
  --control python \
  --repetitions 5
```

Suite requirements:

- `--suite` must be used with `--experiment`.
- `--suite` and `--task` cannot be used together.
- The suite directory must contain at least one task directory.
- Task IDs must be unique within the suite.
- Task directories and their contents cannot contain symbolic links.

Tameshi discovers immediate, non-hidden task directories in the suite. It records task metadata and SHA-256 hashes of task contents for experiment reproducibility.

Use `--max-runs` to limit the maximum number of scheduled experiment runs.

Multi-task experiments provide task-level observations for statistical comparisons, helping prevent results from depending on a single benchmark task.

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

## Statistical Comparison

Tameshi evaluates whether the selected skill improves end-to-end task success.

Two comparisons are calculated independently:

| Comparison | Priority | Purpose |
|---|---|---|
| Skill vs control | Primary | Measures improvement over the alternative control context |
| Skill vs baseline | Secondary | Measures improvement over the unmodified task context |

### Outcome and Effect Size

The outcome is binary end-to-end success:

- `1`: Agent execution succeeded and task evaluation passed.
- `0`: Otherwise, for a valid observation.

For each task and repetition, Tameshi pairs the skill observation with the corresponding comparator observation.

The difference is measured in percentage points. Positive effects favor the skill; negative effects favor the comparator.

Tasks receive equal weight in the overall effect estimate, so tasks with more valid repetitions do not automatically dominate the result.

### Confidence Intervals and Verdicts

Tameshi uses hierarchical paired bootstrap inference with these defaults:

| Setting | Default |
|---|---|
| Confidence level | 95% |
| Bootstrap resamples | 10,000 |
| Minimum contributing tasks for an inferential confidence interval | 10 |
| Sampling unit | Task |
| Task weighting | Equal |

The bootstrap samples tasks and then matched repetitions within each sampled task.

The verdict is determined from the confidence interval:

| Result | Verdict |
|---|---|
| Entire interval above zero | `helped` |
| Entire interval below zero | `hurt` |
| Interval includes zero | `inconclusive` |

When there are matched observations but fewer than 10 contributing tasks, Tameshi reports the estimated effect without an inferential confidence interval.

When no valid matched pairs exist, the comparison is inconclusive and no effect estimate or confidence interval is reported.

An inconclusive result does not establish equivalence between conditions.

### Excluded Observations

Invalid observations, duplicate observations, infrastructure failures, missing observations, and metadata conflicts are accounted for in the comparison.

They are not automatically treated as unsuccessful task outcomes.

Tameshi reports matched-pair coverage and exclusion reasons so that results can be interpreted alongside the available evidence.

For the full methodology, assumptions, formulas, validation approach, and limitations, see [Statistical Comparison Methodology](statistical-methodology.md).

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
- Task, provider, and model information.
- Number of repetitions and random seed.
- Selected conditions.
- Skill and control file paths and SHA-256 hashes.
- Execution order and run IDs.

For suite experiments, task metadata and task content hashes are also recorded.

The experiment record contains aggregated metrics, individual run results, and statistical comparison results when available.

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

Display an experiment audit without individual run details:

```bash
tameshi reports show EXPERIMENT_ID --summary-only
```

Display complete artifact details:

```bash
tameshi reports show EXPERIMENT_ID --full
```

## Exporting Results

Export an individual experiment:

```bash
tameshi reports export EXPERIMENT_ID \
  --type benchmark_experiment \
  --format json
```

Benchmark experiment exports support JSON, HTML, TXT, and CSV formats. Statistical comparison results are included when available.

For archive-wide reports and other export options, see the [Reports Guide](reports.md).

## Next Steps

- [Getting Started](getting-started.md)
- [Providers](providers.md)
- [Skills and Controls](skills-and-controls.md)
- [Reports](reports.md)
- [Statistical Comparison Methodology](statistical-methodology.md)