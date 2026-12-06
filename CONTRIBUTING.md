# Contributing to Darwin

Thank you for your interest in contributing to Darwin! This document provides guidelines for contributing to the project.

## Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Getting Started](#getting-started)
- [Development Setup](#development-setup)
- [Making Changes](#making-changes)
- [Testing](#testing)
- [Code Style](#code-style)
- [Commit Messages](#commit-messages)
- [Pull Request Process](#pull-request-process)
- [Release Process](#release-process)

## Code of Conduct

This project follows the [Contributor Covenant Code of Conduct](CODE_OF_CONDUCT.md). By participating, you agree to uphold this code.

## Getting Started

### Prerequisites

- Python 3.11+
- Git
- pip (or poetry/uv)

### Fork & Clone

```bash
# Fork the repo on GitHub, then clone your fork
git clone https://github.com/YOUR_USERNAME/Darwin.git
cd Darwin

# Add upstream remote
git remote add upstream https://github.com/NathaBarbosa/Darwin.git
```

## Development Setup

### Quick Setup (recommended)

```bash
# Using the provided script
./scripts/setup-dev.sh

# Or manually:
pip install -e .[dev,all]
pre-commit install
```

### Manual Setup

```bash
# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows

# Install in development mode with all extras
pip install -U pip
pip install -e .[dev,langchain,langflow,docs]

# Install pre-commit hooks
pre-commit install
pre-commit install --hook-type commit-msg
```

### Configuration

Copy the example config and add your API keys:

```bash
cp config/agents.yaml.example config/agents.yaml
# Edit config/agents.yaml with your API keys
```

## Making Changes

### Branch Naming

- `feature/<short-description>` - New features
- `fix/<short-description>` - Bug fixes
- `refactor/<short-description>` - Code refactoring
- `docs/<short-description>` - Documentation updates
- `chore/<short-description>` - Maintenance tasks

### Development Workflow

```bash
# 1. Create feature branch
git checkout -b feature/my-awesome-feature

# 2. Make changes
# ... edit code ...

# 3. Run tests locally
pytest tests -v

# 4. Run linters
ruff check .
black --check .
mypy darwin --ignore-missing-imports

# 5. Run pre-commit
pre-commit run --all-files

# 6. Commit (uses conventional commits)
git add .
git commit -m "feat: add amazing new feature"

# 6. Push and create PR
git push origin feature/my-awesome-feature
```

## Testing

### Running Tests

```bash
# All tests
pytest tests -v

# Specific test file
pytest tests/langchain/test_integration.py -v

# With coverage
pytest tests --cov=darwin --cov-report=html

# Integration tests only
pytest tests/langchain tests/debate -v

# Watch mode (requires pytest-watch)
ptw tests -- -v
```

### Test Structure

```
tests/
├── langchain/
│   └── test_integration.py    # LangChain integration tests
├── debate/
│   └── test_debate_integration.py  # Debate pattern tests
└── (future test modules)
```

### Writing Tests

- Use pytest fixtures for common setup
- Mock external API calls
- Test both success and error paths
- Keep tests fast (< 100ms each)
- Use descriptive test names: `test_should_return_error_when_api_key_missing`

## Code Style

### Linting & Formatting

We use:
- **Ruff** - Fast linter (replaces flake8, isort, pyupgrade)
- **Black** - Code formatter (line length: 100)
- **MyPy** - Static type checking

```bash
# Auto-fix
ruff check --fix .
black .

# Check only
ruff check .
black --check .
mypy darwin --ignore-missing-imports
```

### Type Hints

- Use type hints for all public functions
- Use `typing` module for complex types
- Prefer `list[str]` over `List[str]` (Python 3.9+)

### Imports

```python
# Standard library
import os
import json
from pathlib import Path
from typing import Dict, List, Optional

# Third party
from langchain_core.tools import BaseTool
from pydantic import BaseModel

# Local
from darwin.agents.registry import AgentRegistry
```

## Commit Messages

We follow [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>[optional scope]: <description>

[optional body]

[optional footer(s)]
```

### Types

- `feat:` - New feature
- `fix:` - Bug fix
- `refactor:` - Code refactoring (no behavior change)
- `docs:` - Documentation only
- `style:` - Formatting, missing semicolons, etc.
- `test:` - Adding/updating tests
- `chore:` - Maintenance (deps, build, etc.)
- `perf:` - Performance improvement
- `ci:` - CI/CD changes
- `revert:` - Reverting a commit

### Examples

```
feat(langchain): add DebateRunnable for structured debates

fix(budget): handle zero daily limit correctly

refactor(orchestrator): simplify execution node logic

docs(readme): add quickstart guide for new users

chore(deps): update langchain to 0.3.0

ci: add security scanning with bandit
```

## Pull Request Process

### Before Submitting

- [ ] All tests pass
- [ ] Linting passes (`ruff`, `black`, `mypy`)
- [ ] Pre-commit hooks pass
- [ ] Documentation updated (if applicable)
- [ ] Changelog entry added (for features/fixes)

### PR Template

```markdown
## Description
Brief description of changes

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Breaking change
- [ ] Documentation update
- [ ] Refactoring

## Testing
- [ ] Unit tests pass
- [ ] Integration tests pass
- [ ] Manual testing done

## Checklist
- [ ] Code follows style guidelines
- [ ] Self-review completed
- [ ] Comments added for complex logic
- [ ] Documentation updated
- [ ] No new warnings from linters
```

### Review Process

1. Automated checks run (CI)
2. Code owner review (assigned automatically)
3. At least 1 approval required
4. All conversations resolved
5. Merge (squash and merge preferred)

## Release Process

### Versioning

We follow [Semantic Versioning](https://semver.org/):

- `MAJOR.MINOR.PATCH`
- `MAJOR` - Breaking changes
- `MINOR` - New features (backward compatible)
- `PATCH` - Bug fixes (backward compatible)

### Release Steps

1. **Create release branch**
   ```bash
   git checkout -b release/v2.1.0
   ```

2. **Update version**
   - Update `pyproject.toml` version
   - Update `darwin/__init__.py` `__version__`
   - Update `CHANGELOG.md`

2. **Create PR & merge**

3. **Create GitHub Release**
   - Tag: `v2.1.0`
   - Title: `Darwin v2.1.0`
   - Generate release notes

4. **Automated publishing** (triggered by release)
   - PyPI package
   - Docker image to GHCR
   - GitHub Pages docs

### Hotfix Process

For critical bugs in production:

```bash
git checkout -b hotfix/v2.0.1 main
# Fix bug
git commit -m "fix: critical bug in budget calculation"
git tag v2.0.1
git push origin v2.0.1
# CI/CD publishes automatically
```

## Architecture Overview

```
darwin/
├── agents/           # Agent registry & caller
├── budget/           # Token budget management
├── debate/           # Debate pattern implementation
├── handoff/          # Context handoff between subtasks
├── langchain/        # LangChain integration
├── langflow/         # LangFlow visual components
├── observability/    # LangSmith tracing, metrics, dashboard
├── orchestrator/     # Main orchestration graph
├── planning/         # Task planning & decomposition
├── routing/          # Complexity-based tier routing
├── self_modification/# Code/config self-modification
├── tools/            # Built-in tools (Python, web, files)
└── validation/       # Artifact validators
```

## Getting Help

- **Issues**: [GitHub Issues](https://github.com/NathaBarbosa/Darwin/issues)
- **Discussions**: [GitHub Discussions](https://github.com/NathaBarbosa/Darwin/discussions)
- **Discord**: [Join our Discord](#) (link TBD)

## Recognition

Contributors are recognized in:
- `AUTHORS.md`
- Release notes
- GitHub contributors graph

Thank you for contributing to Darwin! 🚀