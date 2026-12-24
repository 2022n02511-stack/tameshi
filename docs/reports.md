# Reports

Tameshi automatically saves benchmark runs and controlled experiments. The report management commands let you discover, inspect, and export these results.

## Default storage location

Reports are stored in Tameshi's application data directory.

| Platform | Default directory |
|---|---|
| Linux | `~/.local/share/tameshi/runs` |
| macOS | `~/Library/Application Support/tameshi/runs` |
| Windows | `%LOCALAPPDATA%/tameshi/runs` |

On Linux, Tameshi respects `XDG_DATA_HOME` when it is set.

You can override the location using `--runs-dir`:

```bash
tameshi reports list --runs-dir ./my-runs
```

## Discover saved reports

List all discovered reports:

```bash
tameshi reports list
```

Tameshi displays the report type, status, ID, and date. Results are sorted newest first.

Two benchmark report types are supported:

| Type | Description |
|---|---|
| `benchmark_run` | Individual benchmark execution |
| `benchmark_experiment` | Controlled baseline/skill/control experiment |

### Filter by report type

Use `--type` to narrow the listing:

```bash
tameshi reports list --type benchmark_run
tameshi reports list --type benchmark_experiment
```

## View a report

Use `reports show` with a report ID:

```bash
tameshi reports show RUN_ID
```

For an experiment:

```bash
tameshi reports show EXPERIMENT_ID
```

If an ID is ambiguous between a benchmark run and an experiment, specify the type:

```bash
tameshi reports show REPORT_ID --type benchmark_run
```

### Experiment audit

Use `--summary-only` to display the experiment audit without individual run details:

```bash
tameshi reports show EXPERIMENT_ID --summary-only
```

Experiment reports include statistical comparisons:

- **Skill vs control** — the primary comparison.
- **Skill vs baseline** — the secondary comparison.
- Estimated effect in percentage points.
- Confidence interval and verdict when sufficient evidence is available.
- Matched-pair coverage and excluded observations.

The statistical comparison uses paired task/repetition observations and hierarchical paired bootstrap inference. Missing, invalid, duplicate, and infrastructure-failed observations are accounted for rather than automatically treated as failures.

A comparison can be inconclusive when there are no valid matched pairs, fewer than the minimum required contributing tasks, or when its confidence interval includes zero. An inconclusive result does not establish that two conditions are equivalent.

See the [Statistical Comparison Methodology](statistical-methodology.md) for the method, assumptions, and limitations.

### Full artifact details

Add `--full` to include complete prompts, responses, and tool arguments:

```bash
tameshi reports show RUN_ID --full
```

For experiments:

```bash
tameshi reports show EXPERIMENT_ID --full
```

The `show` command supports individual benchmark runs and benchmark experiments.

## Export reports

Tameshi supports JSON, HTML, TXT, and CSV exports for benchmark runs, experiments, and archives. Comparison exports support CSV.

### Export an archive

An archive contains saved benchmark results:

```bash
tameshi reports export \
  --type archive \
  --format html
```

Supported archive formats:

- `json`
- `html`
- `txt`
- `csv`

For example:

```bash
tameshi reports export --type archive --format csv
```

Archive reports provide an overview of recorded benchmark results. Their aggregate statistics are descriptive; use individual experiment comparisons for controlled statistical conclusions.

### Export an individual benchmark report

Export a benchmark run:

```bash
tameshi reports export RUN_ID \
  --type benchmark_run \
  --format json
```

Export an experiment:

```bash
tameshi reports export EXPERIMENT_ID \
  --type benchmark_experiment \
  --format html
```

Both report types support JSON, HTML, TXT, and CSV formats. Experiment exports include the statistical comparison when available.

### Export comparison results

Comparison exports support CSV:

```bash
tameshi reports export \
  --type comparison \
  --format csv
```

### Choose an output path

Use `--output` to specify where an export should be written:

```bash
tameshi reports export \
  --type archive \
  --format html \
  --output ./reports/benchmark-archive.html
```

If omitted, Tameshi selects its default output location.

## Export format reference

| Report type | JSON | HTML | TXT | CSV |
|---|:---:|:---:|:---:|:---:|
| Archive | Yes | Yes | Yes | Yes |
| Individual benchmark run | Yes | Yes | Yes | Yes |
| Benchmark experiment | Yes | Yes | Yes | Yes |
| Comparison | No | No | No | Yes |

## Related commands

The main CLI also provides direct report and artifact options:

```bash
# Display provider and model usage
tameshi --provider groq --model openai/gpt-oss-20b --usage

# Display the benchmark archive
tameshi --archive

# Display an individual run's artifacts
tameshi --run-details RUN_ID

# Display complete artifact details
tameshi --run-details RUN_ID --full

# Display experiment details
tameshi --experiment-details EXPERIMENT_ID
```

Use `tameshi --help` for the complete command reference.

Multi-agent analysis and orchestration reports are managed separately through `tameshi-agents`.