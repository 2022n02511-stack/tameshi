# Getting Started

This guide walks you through installing Tameshi, configuring an AI provider, and running your first benchmark.

## Requirements

- Python 3.10 or later
- An API key from at least one supported provider

## Installation

Install Tameshi from PyPI:

```bash
python -m pip install tameshi
```

Verify the installation:

```bash
tameshi --version
```

## Configure a Provider

Tameshi supports five model providers:

| Provider | Environment variable |
|---|---|
| Groq | `GROQ_API_KEY` |
| Gemini | `GEMINI_API_KEY` |
| OpenAI | `OPENAI_API_KEY` |
| Claude | `ANTHROPIC_API_KEY` |
| Mistral | `MISTRAL_API_KEY` |

Set the environment variable for your chosen provider.

For example, with Groq:

```bash
export GROQ_API_KEY="your-api-key"
```

Replace the placeholder with your actual API key. Never commit API keys to your repository.

## List Available Models

To see the models available through your provider account:

```bash
tameshi --provider groq --list-models
```

Change `groq` to your selected provider.

## Run Your First Benchmark

Tameshi includes a built-in `hello_world` task.

Run it using Groq:

```bash
tameshi --provider groq --model openai/gpt-oss-20b --task hello_world
```

The agent receives a coding task to create `greeting.py` with a `greet()` function returning `"Hello, world!"`.

Tameshi then evaluates the generated solution using pytest.

## Inspect Benchmark Results

Each benchmark run records its execution details and evaluation results.

Use the run ID to inspect the full report:

```bash
tameshi --run-details RUN_ID
```

Replace `RUN_ID` with the ID printed by your benchmark run.

To list saved reports:

```bash
tameshi reports list
```

## Where Are Runs Stored?

By default, Tameshi stores benchmark runs and reports in the user's local application data directory.

You can specify a different location with:

```bash
tameshi --runs-dir ./my-runs --provider groq --model openai/gpt-oss-20b --task hello_world
```

## Next Steps

- [Benchmarking](benchmarking.md)
- [Providers](providers.md)
- [Skills and Controls](skills-and-controls.md)
- [Reports](reports.md)
- [Multi-Agent Orchestration](orchestration.md)
- [Configuration](configuration.md)
- [CLI Reference](cli-reference.md)
- [Worked Example](../examples/README.md)