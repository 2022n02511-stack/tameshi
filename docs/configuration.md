# Configuration

Tameshi is configured primarily through command-line arguments and environment variables. It does not require a separate configuration file for ordinary benchmark runs.

## 1. API keys

Tameshi reads provider API keys from environment variables.

| Provider | Environment variable |
|---|---|
| Groq | `GROQ_API_KEY` |
| Gemini | `GEMINI_API_KEY` |
| OpenAI | `OPENAI_API_KEY` |
| Claude | `ANTHROPIC_API_KEY` |
| Mistral | `MISTRAL_API_KEY` |

### Set an API key

On Linux and macOS, export the key in your terminal:

```bash
export GROQ_API_KEY="your-api-key"
```

For other providers, use the corresponding variable:

```bash
export GEMINI_API_KEY="your-api-key"
export OPENAI_API_KEY="your-api-key"
export ANTHROPIC_API_KEY="your-api-key"
export MISTRAL_API_KEY="your-api-key"
```

These variables are available to Tameshi processes launched from that shell.

To persist a variable across terminal sessions, add its export statement to your shell configuration file, such as `~/.bashrc` or `~/.zshrc`, and reload the file.

**Security:** Never commit API keys to Git, include them in issue reports, or share terminal output containing secrets.

### Missing API keys

If the selected provider's API key is missing, Tameshi raises an error identifying the required environment variable.

## 2. Providers and default models

Tameshi supports five providers.

| Provider | Default model |
|---|---|
| Groq | `openai/gpt-oss-20b` |
| Gemini | `gemini-3.1-flash-lite` |
| OpenAI | `gpt-4o-mini` |
| Claude | `claude-sonnet-4-5` |
| Mistral | `mistral-small-latest` |

These are adapter-level defaults. The CLI's `--model` option defaults to `None`, allowing the selected adapter's default to be used.

### Select a provider and model

```bash
tameshi --provider groq
```

Specify a model explicitly:

```bash
tameshi \
  --provider groq \
  --model openai/gpt-oss-20b
```

List available models for a provider:

```bash
tameshi --provider groq --list-models
```

Model availability and access depend on the provider's API and account.

## 3. Default task

Tameshi uses the bundled `hello_world` task by default.

Run it explicitly:

```bash
tameshi --provider groq --task hello_world
```

You can also supply a custom task directory:

```bash
tameshi --provider groq --task ./my-task
```

A task directory must follow Tameshi's task structure and provide the necessary task definition and evaluation files.

## 4. Execution settings

The main CLI exposes several execution options.

| Option | Default | Description |
|---|---:|---|
| `--max-tool-calls` | 10 | Maximum agent tool calls per run |
| `--repetitions` | 5 | Repetitions per experiment condition |
| `--parallel` | 1 | Maximum concurrent experiment runs |
| `--provider-limit` | None | Maximum simultaneous runs for the selected provider |
| `--runs-dir` | Platform default | Results and report storage directory |

### Tool-call limit

```bash
tameshi \
  --provider groq \
  --max-tool-calls 10
```

Set the limit to zero to disable tool calls:

```bash
tameshi --provider groq --max-tool-calls 0
```

### Experiment concurrency

```bash
tameshi \
  --provider groq \
  --experiment \
  --repetitions 5 \
  --parallel 3 \
  --provider-limit 2
```

`--parallel` controls overall experiment concurrency. `--provider-limit` restricts simultaneous runs for the selected provider.

## 5. Results and data directory

Tameshi stores benchmark runs and reports in a platform-specific application data directory.

| Platform | Default location |
|---|---|
| Linux | `~/.local/share/tameshi/runs` |
| macOS | `~/Library/Application Support/tameshi/runs` |
| Windows | `%LOCALAPPDATA%/tameshi/runs` |

### Linux: XDG data directory

On Linux, Tameshi respects the `XDG_DATA_HOME` environment variable.

For example:

```bash
export XDG_DATA_HOME="$HOME/.local/share"
```

The resulting Tameshi directory is:

```text
$XDG_DATA_HOME/tameshi/runs
```

If `XDG_DATA_HOME` is not set, Tameshi uses `~/.local/share`.

### Use a custom results directory

Override the default location with `--runs-dir`:

```bash
tameshi \
  --provider groq \
  --runs-dir ./tameshi-results
```

The option is also available for report-related commands.

## 6. Debugging

Use `--debug` to display full error tracebacks when troubleshooting:

```bash
tameshi --provider groq --debug
```

Without debug mode, Tameshi uses its normal error reporting.

Common configuration problems include:

- Missing provider API keys.
- Incorrect model identifiers.
- Provider account or model access restrictions.
- Invalid task paths.
- Invalid execution limits.

## 7. Resource configuration

Tameshi includes built-in tasks, skills, and controls inside its installed package.

You can select built-in resources by name or provide custom filesystem paths.

For example:

```bash
tameshi \
  --provider groq \
  --skill python \
  --control python
```

Custom resource paths are also supported:

```bash
tameshi \
  --provider groq \
  --skill ./resources/my-skill/SKILL.md \
  --control ./resources/my-control.md
```

See [Skills and Controls](skills-and-controls.md) for details.

## Related documentation

- [Getting Started](getting-started.md)
- [Providers](providers.md)
- [Benchmarking](benchmarking.md)
- [Skills and Controls](skills-and-controls.md)
- [Reports](reports.md)
- [Multi-Agent Orchestration](orchestration.md)