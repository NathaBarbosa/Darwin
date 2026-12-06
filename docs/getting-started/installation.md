# Installation

## Requirements

- **Python 3.11+** (3.11, 3.12, or 3.13)
- **pip** (or uv/poetry)
- **Git** (for cloning)

## Install from PyPI

```bash
# Core installation
pip install darwin-ai

# With LangChain integration
pip install darwin-ai[langchain]

# With LangFlow visual components
pip install darwin-ai[langflow]

# With observability (LangSmith, dashboard)
pip install darwin-ai[observability]

# With self-modification tools
pip install darwin-ai[self-modification]

# All features
pip install darwin-ai[all]
```

## Install from Source

```bash
# Clone repository
git clone https://github.com/NathaBarbosa/Darwin.git
cd Darwin

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows

# Install in development mode
pip install -U pip
pip install -e .[dev,all]

# Install pre-commit hooks
pre-commit install
pre-commit install --hook-type commit-msg
```

## Using uv (Faster)

```bash
# Install uv if not installed
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install from source with uv
git clone https://github.com/NathaBarbosa/Darwin.git
cd Darwin
uv sync --all-extras
```

## Docker

```bash
# Pull image
docker pull ghcr.io/nathabarbosa/darwin:latest

# Run
docker run -it --rm \
  -v $(pwd)/config:/app/config \
  -v $(pwd)/workspace:/app/workspace \
  -v $(pwd)/logs:/app/logs \
  -e ANTHROPIC_API_KEY \
  -e OPENAI_API_KEY \
  -e GROQ_API_KEY \
  ghcr.io/nathabarbosa/darwin:latest \
  chat "Hello, Darwin!"
```

## Verify Installation

```bash
# Check version
darwin --version

# Run a quick test
darwin chat "What is 2 + 2?"

# List available agents
darwin agents --list

# Check budget
darwin budget
```

## Configuration

Darwin uses a YAML configuration file at `config/agents.yaml`. Copy the example and add your API keys:

```bash
cp config/agents.yaml.example config/agents.yaml
```

Edit `config/agents.yaml` and add your API keys:

```yaml
# Required: at least one provider key
ANTHROPIC_API_KEY: "sk-ant-..."
OPENAI_API_KEY: "sk-..."
GEMINI_API_KEY: "..."

# Optional: free tier providers
GROQ_API_KEY: "gsk_..."
NVIDIA_API_KEY: "nvapi-..."
MISTRAL_API_KEY: "..."
OPENROUTER_API_KEY: "sk-or-..."
CEREBRAS_API_KEY: "..."

# Local Ollama (no key needed)
OLLAMA_BASE_URL: "http://localhost:11434"
```

!!! tip "Minimum Keys"
    You only need **one** API key to start. The more keys you have, the more agents are available for routing, fallbacks, and parallel execution.

## Environment Variables

Darwin loads `.env` files automatically. Create a `.env` in the project root:

```bash
# .env
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...
GROQ_API_KEY=gsk_...
```

## Directory Structure

After first run, Darwin creates:

```
project/
├── config/
│   └── agents.yaml          # Agent configuration
├── workspace/               # Isolated file operations
│   ├── scripts/             # Executed Python scripts
│   └── ...                  # User files
├── logs/
│   ├── darwin.log           # Main log
│   ├── token_usage.jsonl    # Token/cost tracking
│   ├── searches/            # Web search logs
│   └── plans/               # Project plans
└── .env                     # Environment variables (optional)
```

## Next Steps

- [Quickstart](quickstart.md) - Run your first task
- [Configuration](configuration.md) - Detailed config options
- [Examples](../examples/basic-chat.md) - Try the examples