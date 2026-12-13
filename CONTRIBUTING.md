# Contributing to Tameshi

Thank you for your interest in contributing to Tameshi!

Tameshi is an open-source Python framework for benchmarking, evaluating, and orchestrating AI agents. Contributions that improve reliability, usability, documentation, and provider support are welcome.

## 1. Ways to contribute

You can contribute by:

- Reporting bugs and unexpected behavior.
- Suggesting features and improvements.
- Fixing bugs or implementing features.
- Improving documentation and examples.
- Adding or improving provider integrations.
- Writing tests and improving test coverage.

For significant changes, open an issue first to discuss the proposed approach.

## 2. Development setup

### Requirements

- Python 3.10 or newer.
- Git.
- An API key for a supported provider if you want to run live agent benchmarks.

### Fork and clone

Fork the repository on GitHub, then clone your fork:

```bash
git clone https://github.com/YOUR_USERNAME/tameshi.git
cd tameshi
```

Add the original repository as an upstream remote:

```bash
git remote add upstream https://github.com/2022n02511-stack/tameshi.git
```

### Create a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate
```

On Windows:

```powershell
.venv\Scripts\activate
```

### Install the project

Install Tameshi in editable mode:

```bash
python -m pip install -e .
```

Verify the command-line tools:

```bash
tameshi --help
tameshi-agents --help
```

## 3. Project structure

The repository is organized into the following main directories:

| Path | Purpose |
|---|---|
| `skilltest/` | Main Python package and implementation. |
| `skilltest/adapters/` | Model-provider adapters and error handling. |
| `skilltest/orchestration/` | Multi-agent execution, analysis, and reporting. |
| `skilltest/resources/` | Bundled tasks, skills, and controls. |
| `tests/` | Automated test suite. |
| `docs/` | Project documentation. |
| `examples/` | Usage examples. |
| `assets/` | Logo, screenshots, and project visuals. |
| `.github/workflows/` | GitHub Actions workflows. |

## 4. Running tests

Tameshi uses pytest.

Run the complete test suite:

```bash
python -m pytest
```

For more detailed output:

```bash
python -m pytest -v
```

When contributing a bug fix or feature, add or update tests that cover the changed behavior.

Tests should avoid requiring real provider API keys unless they specifically test live provider integration. Prefer mocks and isolated test environments for ordinary automated tests.

## 5. Making changes

Create a dedicated branch for your contribution:

```bash
git checkout -b fix/description
```

Use descriptive branch names, for example:

- `fix/provider-error-handling`
- `feat/report-filtering`
- `docs/improve-installation-guide`
- `test/orchestration`

Keep changes focused and avoid unrelated modifications.

### Code guidelines

- Follow the existing project structure and coding conventions.
- Prefer clear, readable Python code.
- Keep provider-specific behavior inside the appropriate adapter.
- Handle errors consistently and avoid exposing sensitive information.
- Preserve compatibility with Python 3.10 and newer.
- Add tests for new functionality and bug fixes.
- Update relevant documentation when behavior or CLI options change.

Do not introduce unnecessary dependencies.

## 6. Documentation contributions

Documentation lives in `docs/`, with the main project overview and installation instructions in `README.md`.

When changing a feature, update the relevant documentation.

When adding examples:

- Keep them reproducible.
- Explain required configuration.
- Avoid including real API keys or credentials.
- Use supported CLI options and actual project behavior.

## 7. Pull request process

Before submitting a pull request:

1. Make sure your changes are focused.
2. Run the relevant tests.
3. Update documentation where necessary.
4. Review your changes for accidental secrets or generated files.
5. Commit your changes with a descriptive message.
6. Push your branch to your fork.

Example:

```bash
git add .
git commit -m "Fix provider error handling"
git push origin fix/description
```

Open a pull request against the `main` branch of the official Tameshi repository.

Include:

- A concise description of the change.
- The problem it addresses.
- Relevant issue references.
- Tests performed.
- Screenshots or terminal output when useful.

GitHub Actions CI will automatically validate pull requests.

## 8. Reporting bugs and requesting features

Use the GitHub issue tracker:

https://github.com/2022n02511-stack/tameshi/issues

For bug reports, include:

- Tameshi and Python versions.
- Operating system.
- Provider and model, when relevant.
- Steps to reproduce the issue.
- Expected and actual behavior.
- Sanitized error output.

For feature requests, describe the problem, proposed solution, and expected behavior.

Never include API keys, passwords, access tokens, or private data.

## 9. Security

If you discover a security vulnerability, avoid publishing sensitive exploit details in a public issue. Contact the maintainers privately through the repository's available security reporting channel.

Never commit `.env` files, credentials, private datasets, or generated artifacts containing sensitive information.

## 10. License

By contributing to Tameshi, you agree that your contributions will be distributed under the project's existing license.

Thank you for helping improve Tameshi!