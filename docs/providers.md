# Providers

Tameshi supports five AI providers. Each provider requires its own API key, supplied through an environment variable.

## Supported Providers

| Provider | API key environment variable | Default model |
|---|---|---|
| Groq | `GROQ_API_KEY` | `openai/gpt-oss-20b` |
| Gemini | `GEMINI_API_KEY` | `gemini-3.1-flash-lite` |
| OpenAI | `OPENAI_API_KEY` | `gpt-4o-mini` |
| Claude | `ANTHROPIC_API_KEY` | `claude-sonnet-4-5` |
| Mistral | `MISTRAL_API_KEY` | `mistral-small-latest` |

## API Key Configuration

Set the environment variable corresponding to your chosen provider.

### Groq

```bash
export GROQ_API_KEY="your-api-key"
```

### Gemini

```bash
export GEMINI_API_KEY="your-api-key"
```

### OpenAI

```bash
export OPENAI_API_KEY="your-api-key"
```

### Claude

```bash
export ANTHROPIC_API_KEY="your-api-key"
```

### Mistral

```bash
export MISTRAL_API_KEY="your-api-key"
```

Do not commit API keys to version control. For persistent configuration, use your shell's environment configuration or a secure secrets manager.

## Selecting a Provider

Choose a provider with `--provider`:

```bash
tameshi --provider groq
```

Supported values:

- `groq`
- `gemini`
- `openai`
- `claude`
- `mistral`

## Selecting a Model

Use `--model` to override the provider's default model:

```bash
tameshi --provider groq --model openai/gpt-oss-20b
```

If `--model` is omitted, Tameshi uses the default model configured by the selected adapter.

## Listing Available Models

Tameshi can query the selected provider for models available to your account:

```bash
tameshi --provider groq --list-models
```

Replace `groq` with another supported provider as needed.

You can then select a listed model using `--model`.

## Running a Benchmark

A complete benchmark command looks like this:

```bash
tameshi --provider groq --model openai/gpt-oss-20b --task hello_world
```

The `--task` argument accepts a built-in task name or a path to a task directory.

## Troubleshooting

**Missing API key**

Check that the correct environment variable is set:

```bash
echo "$GROQ_API_KEY"
```

Replace the variable name with the one for your provider. Avoid sharing the resulting key in logs or screenshots.

**Model unavailable**

List the models available to your account:

```bash
tameshi --provider groq --list-models
```

Make sure the model ID passed to `--model` is supported by your provider account.

**Debugging errors**

Use `--debug` to display full error tracebacks:

```bash
tameshi --debug --provider groq --task hello_world
```

For more information, see the [Getting Started](getting-started.md) guide.