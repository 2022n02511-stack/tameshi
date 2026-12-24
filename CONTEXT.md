# Tameshi — Development Context

> **Purpose:** This document preserves the product vision, architecture, implementation decisions, development conventions, technical details, and project history of Tameshi. It is intended to help future contributors and AI assistants continue development without reconstructing decisions from previous conversations.
>
> **Last updated:** 2026-12-24
>
> **Important:** This is a development handover document, not a substitute for the source code. When implementation and this document disagree, inspect the current source code and tests, then update this document.

---

## 1. Project identity

**Public project name:** Tameshi  
**Python package/module:** `skilltest`  
**Repository:** `2022n02511-stack/tameshi`  
**Primary language:** Python  
**Minimum supported Python version:** Python 3.10  
**Distribution:** PyPI package `tameshi`

Tameshi is a Python framework for benchmarking and evaluating AI agents. It provides repeatable task execution, automated evaluation, controlled experiments, statistical comparisons, execution artifacts, reporting, and separate multi-agent workflows.

The public product identity is **Tameshi**, not SkillTest. The internal Python package name `skilltest` is retained for compatibility.

### Product description

Tameshi investigates whether additional context, such as a skill document, measurably improves an AI agent's ability to complete tasks.

Its central question is:

> Does this skill measurably help an agent, and by how much?

The primary product is an experiment and evaluation engine, not a multi-agent framework.

Multi-agent orchestration and analysis are additional capabilities, but they must not obscure or redefine the core benchmarking product.

### Product constraints

- CLI-first Python package.
- No browser-based or Streamlit interface.
- No npm/npx-based product workflow.
- Support multiple model providers.
- Preserve repeatability and auditability.
- Prefer controlled experiments over comparisons of unrelated aggregate results.
- Keep the terminal interface compact and useful.
- Avoid unnecessary redesigns of existing Rich layouts.
- Do not introduce Plotext.

---

## 2. Repository and package conventions

Repository development path used previously:

`~/Documents/skilltest`

Python package:

`skilltest`

CLI entry points:

- `tameshi=skilltest.cli:main`
- `tameshi-agents=skilltest.orchestration.cli:main`

Python requirement: `>=3.10`.

Default Linux run directory:

`~/.local/share/tameshi/runs`

The application data directory follows platform conventions. On Linux, `XDG_DATA_HOME` can override the default base directory.

### Development conventions

- Use `runclip` for shell commands when working interactively. It runs the command and copies its output to the clipboard.
- Prefer targeted changes over broad refactoring.
- Preserve established interfaces unless there is a clear reason to change them.
- Run relevant tests before considering a change complete.
- Run the full test suite before committing.
- Do not commit with failing tests.
- Review `git diff` and `git diff --check` before committing.
- Prefer clear, conventional commit messages.
- Do not silently change public product naming or CLI terminology.
- Avoid unrelated UI, formatting, or architecture changes during focused tasks.

Example:

```bash
runclip git status --short --branch
runclip git diff --check
runclip python -m pytest
```

---

## 3. Product architecture

Tameshi contains two related but distinct CLI workflows.

### 3.1 `tameshi`

The primary benchmarking CLI handles:

- Individual benchmark runs.
- Controlled experiments.
- Multi-task experiment suites.
- Skill and control comparisons.
- Statistical analysis.
- Run and experiment artifacts.
- Usage reporting.
- Archive reporting.
- Benchmark report discovery, viewing, and export.
- Automated skill evaluation through `tameshi check-skill`.

#### Automated skill evaluation

`tameshi check-skill` is a CI-friendly command that evaluates whether a
skill improves agent performance compared with a control.

It:
- Runs a controlled experiment using a single task or multi-task suite.
- Uses skill-versus-control as its primary statistical comparison.
- Reports the effect, confidence interval, inference status, and verdict.
- Returns an exit code suitable for CI automation.

Exit code `0` means the experiment completed and the primary comparison
supports `HELPED`. Other outcomes return a non-zero exit code.

The command is implemented in the main `tameshi` CLI. It is not a
separate agent orchestration workflow.

### 3.2 `tameshi-agents`

The separate multi-agent CLI handles:

- Running multiple agents against the same task.
- Assigning different tasks to different agents.
- Multi-agent project analysis.
- Agent manifests and configuration.
- Provider-specific concurrency limits.
- Cross-run comparison.
- Orchestration and analysis report management.

These workflows share project infrastructure but should not be conflated.

In particular, statistical comparison functionality developed for benchmark experiments belongs to `tameshi`, not automatically to `tameshi-agents`.

---

## 4. Core benchmarking model

Tameshi executes an agent against a benchmark task and evaluates the resulting workspace using automated tests.

A benchmark run records information such as:

- Provider and model.
- Task identity and configuration.
- Agent execution results.
- Tool calls and execution artifacts.
- Evaluation results.
- Token usage.
- Errors and failure information.
- Run metadata.

A benchmark task is a directory containing a `task.json` configuration and the directories referenced by that configuration.

Example:

```text
my-task/
├── task.json
├── setup/
│   └── starter.py
└── tests/
    └── test_solution.py
```

Example configuration:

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

The evaluator uses task-specific tests to assess the agent's work.

### Bundled resources

Existing bundled examples include:

**Tasks**
- `hello_world`
- `buggy_calculator`
- `buggy_transaction_processor`

**Skills**
- `python`
- `python-debugging`
- `transaction-processing`

**Controls**
- `python`
- `python-debugging`
- `python-reference`

The default task is `skilltest/resources/tasks/hello_world`.

Do not assume these are the only possible resources. Custom tasks, skills, and controls are supported through paths.

---

### Rate limiting
- Shared, thread-safe request-rate limiter implemented across all five providers.
- API retries are paced; `list_models` requests are not.
- Configurable through `--rate-limit` and `--rate-limit-rpm`.
- Default when enabled: 15 RPM.
- `check-skill` rate limiting is disabled by default.
- Rate-limiting behavior documented in README.md, docs/cli-reference.md, and docs/providers.md.

## 5. Providers and models

Supported provider identifiers:

| Provider | Environment variable |
|---|---|
| Groq | `GROQ_API_KEY` |
| Gemini | `GEMINI_API_KEY` |
| OpenAI | `OPENAI_API_KEY` |
| Claude | `ANTHROPIC_API_KEY` |
| Mistral | `MISTRAL_API_KEY` |

Environment variable names are prefixes for provider configuration. Never store actual API keys in this document or in the repository.

Previously used or configured model examples:

- Groq: `openai/gpt-oss-20b`
- Gemini: `gemini-3.1-flash-lite`
- OpenAI: `gpt-4o-mini`
- Claude: `claude-sonnet-4-5`
- Mistral: `mistral-small-latest`

These are historical examples, not guarantees of current provider availability.

### Tool-call limits

The default maximum tool-call budget is 10 per run.

- `--max-tool-calls N` sets the limit.
- `--max-tool-calls 0` disables tool execution.
- Negative values are rejected.

Provider APIs can fail independently of task execution. Provider API errors and empty responses must not automatically be interpreted as ordinary task failures in statistical analysis.

---

## 6. Controlled experiments

The controlled experiment system evaluates three conditions.

| Condition | Description |
|---|---|
| Baseline | Agent without an additional skill or control document |
| Skill | Agent supplied with a skill document |
| Control | Agent supplied with a control document |

Both `--skill` and `--control` are required when using `--experiment`.

The default number of repetitions is five.

Condition execution order is randomized within repetitions. The experiment records relevant configuration and execution metadata.

Example:

```bash
tameshi \
  --provider groq \
  --model YOUR_MODEL_ID \
  --experiment \
  --skill path/to/SKILL.md \
  --control path/to/control.md \
  --repetitions 5
```

An experiment records:

- Experiment configuration.
- Experiment identifier.
- Task information.
- Skill and control references.
- Relevant file hashes.
- Execution order.
- Run identifiers.
- Individual run results.
- Summary artifacts.
- Statistical comparison results when available.

Experiments must be auditable. A report should make it possible to understand which conditions were tested and which observations contributed to the results.

---

## 7. Multi-task experiment suites

Multi-task suites extend controlled experiments beyond a single benchmark task.

A suite directory contains immediate task subdirectories. Each task directory follows the normal benchmark task structure.

Example:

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

Example:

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

### Suite behavior and validation

The suite loader:

- Discovers immediate task subdirectories.
- Ignores hidden task directories.
- Requires at least one usable task directory.
- Requires unique task IDs.
- Rejects symlinks in suite task directories and their contents.
- Records task metadata.
- Records SHA-256 hashes of relevant files.
- Supports a maximum total scheduled run count through `--max-runs`.

Constraints:

- `--suite` requires `--experiment`.
- `--suite` cannot be combined with `--task`.

The suite system should preserve task identity and provenance so that the experiment can be audited later.

### Scheduling and concurrency

Relevant options include:

- `--repetitions`: repetitions per experiment condition.
- `--parallel`: maximum concurrent runs.
- `--max-runs`: maximum total scheduled runs.
- `--provider-limit N`: maximum simultaneous runs for the selected provider.

The `tameshi` provider limit syntax is an integer limit for the selected provider, not `PROVIDER=LIMIT`.

Do not confuse this with the `tameshi-agents` provider-limit syntax, which uses provider-specific values such as `groq=2`.

---

## 8. Statistical comparison engine

This is a core Tameshi feature.

### 8.1 Purpose

The statistical engine estimates whether a skill improves agent performance compared with a control or baseline condition.

It avoids relying solely on unrelated aggregate success rates.

The engine uses matched task-and-repetition observations to calculate paired differences.

### 8.2 Comparison priorities

Two comparisons are performed:

| Comparison | Priority |
|---|---|
| `skill_vs_control` | Primary |
| `skill_vs_baseline` | Secondary |

The primary comparison evaluates the skill against the control condition.

The secondary comparison evaluates the skill against the baseline condition.

### 8.3 Outcome

The statistical outcome is binary end-to-end success.

An observation is successful only when the relevant execution and evaluation requirements are satisfied.

The comparison measures differences in success probability, expressed in percentage points.

### 8.4 Paired observations

Observations are matched using task identity and repetition.

For a task \(t\) and repetition \(r\):

\[
D_{t,r}=Y_{\mathrm{skill},t,r}-Y_{\mathrm{comparator},t,r}
\]

Here, \(Y\) represents the binary end-to-end success outcome.

The comparison is based on matched observations, not arbitrary comparisons between unrelated runs.

### 8.5 Bootstrap methodology

The implemented method is a hierarchical paired bootstrap.

Default configuration:

| Parameter | Value |
|---|---|
| Method | `hierarchical_paired_bootstrap` |
| Confidence level | 95% |
| Bootstrap resamples | 10,000 |
| Sampling unit | Task |
| Task weighting | Equal |
| Minimum contributing tasks for inferential CI | 10 |

The procedure:

1. Matches valid observations by task and repetition.
2. Calculates paired differences.
3. Resamples tasks.
4. Resamples paired repetitions within sampled tasks.
5. Estimates the effect and confidence interval.

Tasks receive equal weight so that tasks with more repetitions do not automatically dominate the estimate.

### 8.6 Verdict interpretation

The comparison verdict is based on the confidence interval:

| Verdict | Interpretation |
|---|---|
| Helped | Entire confidence interval is above zero |
| Hurt | Entire confidence interval is below zero |
| Inconclusive | Confidence interval includes zero or evidence is insufficient |

A positive effect indicates that the skill condition performed better than the comparator.

A negative effect indicates that the skill condition performed worse.

An interval containing zero does not establish a reliable improvement or degradation.

### 8.7 Insufficient observations

The engine distinguishes between an estimated effect and inferential confidence.

- At least 10 contributing tasks are required for an inferential confidence interval.
- With fewer than 10 contributing tasks, an effect estimate may be reported without an inferential confidence interval.
- With no valid matched pairs, the effect and confidence interval are unavailable.
- Insufficient evidence must not be represented as proof of no effect.

### 8.8 Observation coverage and exclusions

The statistical system accounts for observation coverage and exclusions.

Relevant categories include:

- Valid observations.
- Invalid observations.
- Duplicate observations.
- Infrastructure failures.
- Metadata conflicts.
- Missing observations.

Invalid observations and infrastructure failures are not automatically treated as unsuccessful task outcomes.

They must be excluded from the appropriate paired calculation and accounted for in coverage reporting.

Provider API errors and empty responses are examples of failures that can prevent a valid observation from being produced.

### 8.9 Determinism

The bootstrap procedure is deterministic for a given experiment configuration and seed.

The experiment seed is used when available; the implementation has a fallback seed of 42.

### 8.10 Reporting scope

Statistical comparisons are calculated independently for each experiment.

Unrelated experiments must not be pooled into one inferential statistical verdict.

The global archive provides descriptive aggregate statistics. Individual experiment reports contain their own statistical comparisons.

### 8.11 Limitations

The methodology does not automatically correct for multiple comparisons.

Statistical interpretation depends on the validity of the matched observations, the experiment schedule, and the quality of the underlying benchmark tasks.

Do not claim that a skill causes a general improvement across all models, providers, or task domains based on a single experiment.

See `docs/statistical-methodology.md` for the user-facing methodology documentation.

---

## 9. Reporting and artifacts

Reporting is divided between benchmark reporting and multi-agent reporting.

### 9.1 Benchmark reports

The `tameshi` report system supports:

- `benchmark_run`
- `benchmark_experiment`

Commands:

```bash
tameshi reports list
tameshi reports show REPORT_ID
tameshi reports export REPORT_ID --type benchmark_run --format json
```

Filter by report type:

```bash
tameshi reports list --type benchmark_run
tameshi reports list --type benchmark_experiment
```

Inspect an experiment without individual run details:

```bash
tameshi reports show EXPERIMENT_ID \
  --type benchmark_experiment \
  --summary-only
```

The `--summary-only` option is available under `tameshi reports show`, not as a global option.

Use `--full` to include complete prompts, responses, and tool arguments where supported.

For the flag-based artifact inspection interface:

```bash
tameshi --experiment-details EXPERIMENT_ID
tameshi --run-details RUN_ID
```

The global `--full` flag requires `--experiment-details` or `--run-details`.

### 9.2 Export formats

The benchmark reporting CLI accepts:

- JSON
- HTML
- Plain text
- CSV

Examples:

```bash
tameshi reports export RUN_ID \
  --type benchmark_run \
  --format json

tameshi reports export EXPERIMENT_ID \
  --type benchmark_experiment \
  --format html
```

Archive exports:

```bash
tameshi reports export --type archive --format json
tameshi reports export --type archive --format html
tameshi reports export --type archive --format txt
tameshi reports export --type archive --format csv
```

Comparison export:

```bash
tameshi reports export --type comparison --format csv
```

The CLI supports comparison export as CSV. Do not document other comparison formats unless implementation support is verified.

### 9.3 Archive reporting

The archive provides a global view of discovered benchmark runs and experiments.

It can be filtered by provider and model.

Examples:

```bash
tameshi --archive

tameshi --archive --provider groq

tameshi --archive --model YOUR_MODEL_ID
```

The archive is descriptive and must not be presented as a pooled inferential statistical comparison across unrelated experiments.

### 9.4 Report discovery

The benchmark report discovery system reuses archive discovery and supports benchmark run and experiment records.

The multi-agent report system is separate and managed through `tameshi-agents reports`.

Do not reintroduce analysis and orchestration report types into the `tameshi reports` type choices without an intentional architectural change.

### 9.5 Historical storage layout

Previously established storage conventions include:

```text
runs/
├── <run-id>/
│   └── result.json
├── experiments/
│   └── <experiment-id>/
│       ├── experiment.json
│       └── experiment_manifest.json
├── analysis/
│   └── <analysis-id>/
│       └── summary.json
├── orchestration/
│   └── <orchestration-id>/
│       └── report.json
└── reports/
    ├── archive/
    └── comparison/
```

This is a historical structural reference. Inspect the current implementation before relying on every path or filename.

---

## 10. Multi-agent workflows

The multi-agent system is exposed through `tameshi-agents`.

It supports several workflows.

### 10.1 Initialize a manifest

```bash
tameshi-agents init
```

A starter `agents.json` is created using the bundled example manifest.

Custom path:

```bash
tameshi-agents init --output config/agents.json
```

### 10.2 Same-task execution

Run multiple provider/model combinations against the same task:

```bash
tameshi-agents same-task \
  --task hello_world \
  --agent groq:YOUR_MODEL_ID \
  --agent gemini:YOUR_MODEL_ID
```

The `--agent` argument is repeatable.

### 10.3 Different-task execution

Assign different tasks to different agents:

```bash
tameshi-agents different-tasks \
  --assignment groq:YOUR_MODEL_ID:hello_world \
  --assignment gemini:YOUR_MODEL_ID:buggy_calculator
```

The `--assignment` argument is repeatable.

### 10.4 Concurrency

Relevant options include:

- `--parallel`
- `--max-tool-calls`
- `--provider-limit PROVIDER=LIMIT`
- `--runs-dir`

Example:

```bash
tameshi-agents same-task \
  --task hello_world \
  --agent groq:YOUR_MODEL_ID \
  --agent groq:ANOTHER_MODEL_ID \
  --provider-limit groq=1
```

### 10.5 Multi-agent analysis

The `run` workflow executes agents using a JSON manifest:

```bash
tameshi-agents run --config agents.json
```

It supports read-only project analysis and records individual agent results and a run-level summary.

Runs may complete successfully, partially, or fail depending on agent execution outcomes.

---

## 11. Agent manifest architecture

The generalized manifest layer separates agent configuration from the execution workflow that consumes it.

Important concepts:

- `AgentManifest`: Project-level configuration, execution settings, shared files, and agent definitions.
- `AgentSpec`: Individual agent configuration, including provider, model, task, role, permissions, workspace mode, assigned files, and dependencies.

Manifest validation covers:

- Agent identifiers.
- Paths.
- Permissions.
- Workspace modes.
- Provider limits.
- Dependency relationships.
- Duplicate identifiers.
- Unknown dependencies.
- Self-referencing dependencies.
- Circular dependencies.

### Important distinction: configuration versus execution support

The generic manifest loader supports more configuration modes than the current analysis runner.

The analysis runner has documented limitations:

- `read_only` permissions only.
- `isolated` workspaces only.
- No dependency-based execution.

The loader may accept valid `read_write`, `shared`, or dependency configurations, while the current analysis workflow rejects them.

Do not describe a configuration feature as an implemented execution capability without verifying the relevant runner.

---

## 12. Multi-agent reports and exports

The multi-agent CLI has its own report commands:

```bash
tameshi-agents reports list
tameshi-agents reports show REPORT_ID
tameshi-agents reports export REPORT_ID --type analysis
```

Report types include:

- `analysis`
- `orchestration`

The multi-agent export workflow supports JSON, HTML, CSV, and plain text where implemented.

The separate orchestration export command accepts a report path and format:

```bash
tameshi-agents export \
  --report path/to/report.json \
  --format html
```

Do not confuse these commands with benchmark report export commands.

---

## 13. CLI reference and option distinctions

### `tameshi`

Previously verified global help included:

- `--version`
- `--debug`
- `--provider`
- `--task`
- `--suite`
- `--model`
- `--max-tool-calls`
- `--runs-dir`
- `--list-models`
- `--usage`
- `--archive`
- `--export`
- `--experiment`
- `--repetitions`
- `--parallel`
- `--max-runs`
- `--provider-limit`
- `--skill`
- `--control`
- `--experiment-details`
- `--run-details`
- `--full`
- `reports`

Report subcommands:

- `tameshi reports list`
- `tameshi reports show`
- `tameshi reports export`

The report show command supports `--type`, `--full`, and `--summary-only`.

#### Skill evaluation

```bash
tameshi check-skill --help'''

The report export command supports report types:

- `benchmark_run`
- `benchmark_experiment`
- `archive`
- `comparison`

The export format choices are JSON, HTML, TXT, and CSV, subject to report-type-specific support.

### `tameshi-agents`

Previously established commands:

- `init`
- `same-task`
- `different-tasks`
- `run`
- `compare`
- `reports`
- `export`

Its provider-limit syntax differs from the main CLI.

Always check current help before adding new CLI documentation:

```bash
tameshi --help
tameshi reports show --help
tameshi reports export --help
tameshi-agents --help
```

---

## 14. Testing philosophy

Tests are a release requirement.

A change is not complete merely because the implementation appears correct.

The project uses pytest.

```bash
python -m pytest
```

Provider adapter tests use mocked SDK calls so the test suite does not require live provider API keys.

### Statistical engine test coverage

Previously added tests cover:

- Detecting skill improvement.
- Insufficient task counts for inferential confidence intervals.
- Invalid observations excluded from matched pairs.
- Infrastructure failures excluded from pairs.
- Legacy repetition reconstruction from execution order.
- Deterministic bootstrap behavior.
- Missing schedule metadata.
- Duplicate task IDs making the schedule unavailable.
- Conflicting repetition metadata.

Additional tests should protect:

- Pair matching.
- Coverage accounting.
- Missing observations.
- Invalid observations.
- Duplicate observations.
- Metadata conflicts.
- No-pair behavior.
- Verdict boundaries.
- Experiment report integration.
- Export consistency.

### Reporting tests

Reporting work should verify:

- Run report discovery.
- Experiment report discovery.
- Report filtering.
- Report display modes.
- Summary-only behavior.
- Full artifact behavior.
- Export formats.
- Correct report types.
- Statistical comparison presence where supported.
- Archive behavior.
- Missing or unreadable artifacts.

Do not rely solely on CLI parser tests to claim that every export contains the same data. Inspect actual output and test the serialized payload.

---

## 15. Statistical engine development history and known issue

The statistical comparison engine was developed on:

`feature/statistical-comparison-engine`

A previous detailed experiment exposed an important issue worth preserving for future debugging.

Experiment ID:

`83cefed0384b4bf8b72e1399ec391a69`

Historical experiment characteristics:

- Task: `hello_world`
- Provider: Groq
- Model: `openai/gpt-oss-20b`
- Repetitions: 5
- Runs: 15
- Conditions: baseline, skill, control
- Status: completed

Historical condition results:

| Condition | Runs | Execution passes | Tokens |
|---|---:|---:|---:|
| Baseline | 5 | 4 | 3,396 |
| Skill | 5 | 5 | 7,608 |
| Control | 5 | 5 | 5,294 |

However, the statistical payload reported:

- Scheduled pairs: 5.
- Observed/valid pairs: 0 for skill and control.
- Missing pairs: 5 for both.
- Pair coverage: 0.
- No matched pairs.

This was surprising because the individual runs existed and the experiment completed.

The issue must not be assumed fixed merely because later documentation was updated. If it reappears, inspect:

1. Experiment schedule metadata.
2. Condition-to-run association.
3. Task identifiers.
4. Repetition identifiers.
5. Run metadata reconstruction.
6. Pair eligibility and exclusion reasons.
7. The relationship between `experiment.json`, manifests, and individual run results.

The key debugging principle is to trace one scheduled observation from experiment creation through persisted run metadata into the pairing engine.

---

## 16. Historical archive observations

These values are snapshots from earlier development sessions, not current guaranteed totals.

One historical archive snapshot reported:

- 130 recorded runs.
- 11 experiments.
- 128 valid observations.
- 2 invalid observations.
- 115 execution successes.
- 115 evaluation passes among evaluated runs.
- 115 end-to-end successes.
- 166.3K total tokens.
- Groq-only recorded observations in that snapshot.

These numbers are useful as historical debugging context, not as expected test fixtures or current project claims.

---

## 17. Documentation structure

The following documentation files were updated as part of the statistical engine and suite work:

| File | Responsibility |
|---|---|
| `README.md` | Project overview, quick start, feature summary, commands |
| `docs/benchmarking.md` | Runs, experiments, suites, metrics, statistical overview |
| `docs/reports.md` | Report discovery, inspection, archive, exports |
| `docs/statistical-methodology.md` | Statistical method, assumptions, interpretation |
| `docs/cli-reference.md` | CLI commands and options |
| `docs/examples/check-skill.yml` | Planned GitHub Actions workflow example |

Documentation conventions:

- Keep public-facing descriptions aligned with actual behavior.
- Distinguish `tameshi` from `tameshi-agents`.
- Avoid documenting planned capabilities as implemented.
- Use actual CLI help output as the reference for option names.
- Explain statistical limitations rather than overstating conclusions.
- Keep detailed methodology in its dedicated document.
- Link related documentation pages.
- Update examples when defaults or interfaces change.

Further documentation worth reviewing:

- Troubleshooting guidance.
- Installation instructions.
- README consistency with current CLI help.
- Export format behavior and statistical payload coverage.

---

## 18. Release and packaging history

Tameshi is distributed through PyPI.

A previous release completed successfully:

**Version:** `0.1.3`

Published artifacts:

- `tameshi-0.1.3-py3-none-any.whl`
- `tameshi-0.1.3.tar.gz`

Publishing used PyPI trusted publishing with the environment named `pypi`.

The user cleaned generated build artifacts, caches, and metadata after publishing.

Release practices:

- Verify package metadata and version.
- Run tests.
- Build distribution artifacts.
- Inspect the artifacts.
- Use the configured trusted publishing workflow.
- Verify the release on PyPI.
- Keep generated build artifacts out of version control.

Never assume the current installed or published version without checking.

---

## 19. Design decisions and rejected directions

These decisions should be preserved unless intentionally revisited.

### Product identity

- Public name is Tameshi.
- `skilltest` remains the internal package/module name.
- Do not rename the public product to SkillTest.

### Product focus

- The primary product is an experiment engine for measuring skill effectiveness.
- Multi-agent functionality is separate supporting functionality.
- Do not turn the product into a browser UI or Streamlit application.
- Do not introduce npm/npx as a product installation workflow.

### Statistical interpretation

- Primary comparison: skill vs control.
- Secondary comparison: skill vs baseline.
- Match observations by task and repetition.
- Use equal task weighting.
- Use hierarchical paired bootstrap.
- Do not treat missing or invalid observations as failures.
- Do not pool unrelated experiments into a single inferential result.
- Report insufficient evidence as inconclusive.
- Keep archive summaries descriptive.

### Reporting architecture

- Benchmark reports belong to `tameshi`.
- Analysis and orchestration reports belong to `tameshi-agents`.
- Preserve existing archive discovery and reporting behavior when extending the system.
- Do not merge distinct report schemas without a clear need.

### Development approach

- Prefer targeted changes.
- Avoid unrelated Rich dashboard redesigns.
- Do not add Plotext.
- Keep tests green before committing.
- Preserve existing CLI behavior unless intentionally changing it.

---

## 20. Related agent-platform research

A separate project has also been explored:

`icm-architect`

The related fork is:

`2022n02511-stack/icm-agent-platform`

This is a distinct project and should not be treated as part of Tameshi's current runtime architecture.

Previously discussed design ideas include:

- Stable agent identity.
- Shared workspace ownership.
- Immutable task lifecycle.
- Modular monolith with adapters.
- Runtime adapters for LangGraph, Google ADK, OpenAI Agents SDK, and Claude Agent SDK.
- SQLite initially, with PostgreSQL later.
- Tool gateway and policy engine.
- Audit events.
- Optional runtime SDK integrations.
- ADR-004 defining a runtime adapter contract.

The related ICM repository previously had a `feature/script-security-reliability` branch and commit `9214e07` for workspace script hardening and security tests.

Keep this research separate unless a future architectural decision explicitly connects it to Tameshi.

---

## 21. Current project state — 2026-12-24

### Phase 4 — Automated skill evaluation

**Implementation status:**

- `tameshi check-skill` implemented.
- Supports individual tasks and multi-task suites.
- Supports all five configured providers.
- Uses skill-versus-control as its primary comparison.
- Supports optional request-rate limiting.
- Returns CI-friendly exit codes based on the statistical verdict.
- Tests cover verdict-based exit codes, suite execution, rate limiting, and argument validation.

**Git status:**

- Feature branch: `feature/check-skill-ci`.
- Implementation commit: `d6d1d9c` — `Add check-skill CLI command`.
- Merged locally into `main` using a no-fast-forward merge.
- Push of updated `main` to `origin` still requires verification.

**Documentation:**

- `README.md` updated with automated skill checks.
- `docs/cli-reference.md` updated with the `check-skill` command reference.

**Remaining work:**

- Add a GitHub Actions workflow example.
- Validate the workflow in an external repository.
- Consider packaging a reusable GitHub Action as a separate future deliverable.

A reusable GitHub Action has not been implemented.

The statistical comparison engine and multi-task suite work have been developed and documented.

The documentation updates include:

- Statistical methodology.
- Benchmarking and multi-task suite instructions.
- Benchmark report documentation.
- CLI reference updates.
- README additions for statistical comparisons, suites, and report inspection.

### Recent Git state

The statistical comparison branch was:

`feature/statistical-comparison-engine`

Its latest reported commit before merge:

`91bbc32` — `updated all relevant docs`

The branch was synchronized with its remote at that point.

The changes were merged locally into `main` using a no-fast-forward merge. The user confirmed that the test suite passed after the merge.

**Important pending verification:** The user had not yet confirmed the final push of the merged `main` branch to `origin/main` in the last recorded development state.

Do not assume that push succeeded. Check:

```bash
git status --short --branch
git log -1 --oneline
git log -1 --merges --oneline
```

Then verify remote synchronization:

```bash
git fetch origin
git status --short --branch
```

If `main` is ahead and the merge is ready:

```bash
git push origin main
```

Do not delete the feature branch until the merge and push are confirmed.

### Other historical branches

Branches previously observed:

- `agents-report-system`
- `feature/adapter-error-hardening`
- `feature/generalized-agent-configuration`
- `feature/multi-agent-orchestration`
- `feature/multi-task-experiment-suites`
- `feature/phase-1-reporting-foundation`
- `feature/statistical-comparison-engine`
- `feature/tameshi-html-build-update`
- `parallel-multi-agent`
- `main`

These are historical observations, not a guarantee that all branches still exist or remain active.

---

## 22. Outstanding work and verification checklist

Use this section as a starting point for future development. Re-check the repository before assuming an item remains outstanding.

### Documentation

- [ ] Review README against actual CLI help.
- [ ] Review troubleshooting documentation.
- [ ] Review installation documentation.
- [ ] Verify all documentation links.
- [ ] Verify every documented export format against actual generated output.
- [ ] Confirm statistical comparison fields appear in each supported experiment export.

### Statistical engine

- [ ] Preserve and verify paired matching behavior.
- [ ] Verify schedule metadata and legacy reconstruction.
- [ ] Verify exclusion accounting.
- [ ] Verify no-pair and insufficient-task behavior.
- [ ] Verify experiment reports show both comparisons.
- [ ] Verify JSON, HTML, TXT, and CSV outputs contain the intended statistical information.
- [ ] Ensure the statistical report remains reproducible.

### Multi-task suites

- [ ] Verify suite validation and error messages.
- [ ] Verify unique task IDs.
- [ ] Verify symlink rejection.
- [ ] Verify hidden-directory handling.
- [ ] Verify task hashes and experiment provenance.
- [ ] Verify `--max-runs` scheduling behavior.
- [ ] Verify suite reports and exports.

### Reporting

- [ ] Verify run and experiment report discovery.
- [ ] Verify `--summary-only`.
- [ ] Verify `--full` behavior.
- [ ] Verify archive and comparison exports.
- [ ] Keep benchmark and multi-agent report types separate.

### Release and repository

- [ ] Confirm merged `main` is pushed.
- [ ] Confirm working tree is clean.
- [ ] Run the complete test suite.
- [ ] Review package version and release notes before the next release.
- [ ] Keep secrets and generated artifacts out of Git.

### Automated skill evaluation and CI

- [x] Implement `tameshi check-skill`.
- [x] Support single-task and suite evaluation.
- [x] Implement verdict-based exit codes.
- [x] Add CLI tests for evaluation behavior.
- [x] Update README.
- [x] Update CLI reference.
- [ ] Verify full test suite after the final CLI test additions.
- [ ] Confirm merged `main` is pushed to origin.
- [ ] Add a GitHub Actions workflow example.
- [ ] Test the workflow in an external repository.
- [ ] Consider a reusable GitHub Action after validating the workflow.

---

## 23. Instructions for future AI assistants

When continuing Tameshi development:

1. Read this file first.
2. Inspect the current repository state and relevant source files.
3. Check the latest Git branch, commits, and working-tree status.
4. Treat current source code and tests as authoritative.
5. Preserve the product identity and architectural boundaries documented here.
6. Do not assume historical branches, releases, counts, or experimental results are current.
7. Do not invent implementation details when they have not been verified.
8. Make focused changes and explain why they are necessary.
9. Provide exact commands and file paths.
10. Run relevant tests and the full test suite before recommending a commit.
11. Update this document when an important architectural decision, default, workflow, or project milestone changes.
12. Preserve unresolved bugs and limitations until they are explicitly verified as fixed.

**The goal is continuity:** future development should build on established decisions instead of repeatedly rediscovering, reversing, or accidentally contradicting them.