# Skills and Controls

Tameshi supports controlled experiments that measure whether additional instructions improve an AI agent's performance on a task.

A skill and a control are both Markdown context files, but they serve different purposes:

- **Skill:** The instructions or guidance you want to evaluate.
- **Control:** A reference document used as a comparison condition.
- **Baseline:** The original task prompt, without additional context.

## Built-in resources

Tameshi includes three skills:

| Skill | Description |
|---|---|
| `python` | General Python programming guidance |
| `python-debugging` | Python debugging guidance |
| `transaction-processing` | Transaction-processing guidance |

It also includes three controls:

| Control | Description |
|---|---|
| `python` | Python reference material |
| `python-debugging` | Python debugging reference material |
| `python-reference` | General Python reference material |

These resources are bundled with the package.

Their directory structure is:

```text
skilltest/resources/
├── skills/
│   ├── python/SKILL.md
│   ├── python-debugging/SKILL.md
│   └── transaction-processing/SKILL.md
└── controls/
    ├── python/reference.md
    ├── python-debugging/reference.md
    └── python-reference.md
```

## Using built-in resources

Use `--skill` and `--control` with their resource names.

For example:

```bash
tameshi \
  --provider groq \
  --task buggy_calculator \
  --experiment \
  --skill python-debugging \
  --control python-debugging
```

Tameshi resolves these names to their bundled Markdown files.

## Using custom resources

You can also provide your own Markdown files instead of using bundled resources.

For example:

```bash
tameshi \
  --provider groq \
  --task buggy_calculator \
  --experiment \
  --skill ./my-skills/debugging.md \
  --control ./my-controls/python-reference.md
```

Custom files are resolved as filesystem paths. They must exist and contain readable UTF-8 text.

## How context is applied

Each experiment compares three conditions:

| Condition | Additional context |
|---|---|
| Baseline | None |
| Skill | Skill Markdown file |
| Control | Control Markdown file |

For the skill and control conditions, Tameshi appends the context document to the original task prompt.

The resulting prompt contains a heading and an instruction explaining how the agent should use the additional context.

For example, the skill condition uses:

```text
--- Skill instructions ---
Follow these instructions when completing the task.
```

The control condition uses a corresponding `Control instructions` heading.

The baseline receives only the original task prompt.

## Experiment execution

Tameshi runs all three conditions for each repetition.

The default is five repetitions, giving 15 individual runs:

- 5 baseline runs
- 5 skill runs
- 5 control runs

The execution order is randomized within each repetition to reduce ordering effects.

See [Benchmarking](benchmarking.md) for repetition, parallel execution, provider limits, and experiment metrics.

## Reproducibility and recorded context

Tameshi preserves information about the instructions used in each run.

Each run directory includes:

```text
RUN_ID/
├── prompt.txt
├── result.json
└── workspace/
```

- `prompt.txt` contains the exact prompt sent to the agent.
- `result.json` records run metadata and execution results.
- `workspace/` contains the task's prepared working files.

Tameshi also records SHA-256 hashes of the final prompt and, when applicable, the context file. This helps identify changes between experimental runs.

Each run receives a fresh workspace populated from the task's setup directory.

## Evaluation behavior

After the agent finishes:

1. If agent execution succeeds, Tameshi runs the task's evaluator.
2. If agent execution fails, evaluation is skipped.
3. The run records execution success and evaluation results separately.

This distinction matters: an agent can execute successfully but still fail the task's tests.

## Designing meaningful experiments

For useful comparisons:

- Keep the task identical across all three conditions.
- Use a skill that directly addresses the task.
- Choose a control that provides a reasonable reference for comparison.
- Avoid changing the task, model, or other experimental settings between conditions.
- Use multiple repetitions rather than relying on a single run.
- Interpret results carefully: observed differences do not, by themselves, establish statistical significance or causality.

The goal is to measure whether a particular set of instructions is associated with better task performance under controlled conditions.