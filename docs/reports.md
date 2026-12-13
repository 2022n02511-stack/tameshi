# Reports

Tameshi automatically saves benchmark runs, experiments, multi-agent analysis results, and orchestration reports. The report management commands let you discover, inspect, and export these results.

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

Four report types are supported:

| Type | Description |
|---|---|
| `benchmark_run` | Individual benchmark execution |
| `benchmark_experiment` | Controlled baseline/skill/control experiment |
| `analysis` | Multi-agent analysis report |
| `orchestration` | Multi-agent orchestration report |

### Filter by report type

Use `--type` to narrow the listing:

```bash
tameshi reports list --type benchmark_run
```

Other examples:

```bash
tameshi reports list --type benchmark_experiment
tameshi reports list --type analysis
tameshi reports list --type orchestration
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

### Full artifact details

Add `--full` to include complete prompts, responses, and tool arguments:

```bash
tameshi reports show RUN_ID --full
```

The current `show` command supports individual benchmark runs and benchmark experiments. Analysis and orchestration reports can be discovered and listed, but are not currently supported by this command.

## Export reports

Tameshi supports several export formats, depending on the report type.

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

For example, export a CSV archive:

```bash
tameshi reports export --type archive --format csv
```

### Export an individual benchmark report

Individual benchmark runs and experiments currently support JSON export only:

```bash
tameshi reports export RUN_ID \
  --type benchmark_run \
  --format json
```

For an experiment:

```bash
tameshi reports export EXPERIMENT_ID \
  --type benchmark_experiment \
  --format json
```

### Export comparison results

Comparison exports currently support CSV only:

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
| Individual benchmark run | Yes | No | No | No |
| Benchmark experiment | Yes | No | No | No |
| Comparison | No | No | No | Yes |

Analysis and orchestration reports are discoverable through the report manager, but do not currently have dedicated `reports show` or `reports export` options.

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