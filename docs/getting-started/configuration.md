# Configuration Guide

Darwin is configured via `config/agents.yaml`. This file controls agents, budget, routing, and handoff behavior.

## File Structure

```yaml
agents:
  agent-id:
    provider: <provider>
    model: <model-name>
    capabilities: [...]
    cost_per_1k_input: 0.0
    cost_per_1k_output: 0.0
    context_window: 128000
    priority: 0
    tier: standard

budget:
  daily_limit_usd: 0.50
  warn_at_percent: 80
  hard_stop: true

routing:
  prefer_local: false
  fallback_on_error: true
  max_cost_per_call_usd: 0.05

handoff:
  cost_per_subtask_usd: 0.02
  context_window_percent: 75
  max_subtask_seconds: 120
  compressor_agent: "mistral-small"
```

---

## Agents Section

Each agent entry defines an AI model available for routing.

### Required Fields

| Field | Type | Description |
|-------|------|-------------|
| `provider` | string | Provider name: `anthropic`, `openai`, `gemini`, `groq`, `nvidia`, `cerebras`, `mistral`, `openrouter`, `ollama` |
| `model` | string | Model identifier (provider-specific) |
| `capabilities` | list | List of capability strings |
| `cost_per_1k_input` | float | Cost per 1K input tokens (USD) |
| `cost_per_1k_output` | float | Cost per 1K output tokens (USD) |
| `context_window` | int | Maximum context tokens |
| `priority` | int | Lower = higher preference (0 = highest) |
| `tier` | string | `economy`, `standard`, or `premium` |

### Capabilities

Available capabilities:
- `reason` - General reasoning
- `code` - Code generation/analysis
- `plan` - Planning/architecture
- `summarize` - Summarization
- `qa` - Question answering
- `rewrite` - Rewriting/editing
- `classify` - Classification
- `structured_output` - JSON/formatted output
- `tool_use` - Tool calling
- `classify` - Classification
- `debate` - Debate participation

### Tier System

| Tier | Use Case | Examples |
|------|----------|----------|
| `economy` | Simple, mechanical tasks | Classification, formatting, extraction |
| `standard` | Most tasks | Research, writing, standard QA |
| `premium` | Complex reasoning | Code, planning, synthesis, debate |

The router automatically selects tier based on task complexity.

### Example Agents

```yaml
agents:
  # Free tier Groq - fast, good for standard tasks
  groq-fast:
    provider: groq
    model: llama-3.1-8b-instant
    capabilities: [summarize, qa, classify, rewrite]
    cost_per_1k_input: 0.0
    cost_per_1k_output: 0.0
    context_window: 131072
    priority: 0
    tier: economy

  # Premium NVIDIA for complex reasoning
  nvidia-reasoner:
    provider: nvidia
    model: deepseek-ai/deepseek-r1-0528
    capabilities: [reason, code, summarize, qa, debate]
    cost_per_1k_input: 0.0
    cost_per_1k_output: 0.0
    context_window: 64000
    priority: 2
    tier: premium
```

---

## Budget Section

Controls token/cost tracking and limits.

```yaml
budget:
  daily_limit_usd: 0.50        # Hard limit per day (USD)
  warn_at_percent: 80          # Warn when this % reached
  hard_stop: true              # Block calls when limit exceeded
```

### Behavior

- Tracks tokens and estimated cost per agent call
- Logs to `logs/token_usage.jsonl` (JSONL format)
- At `warn_at_percent`: logs warning, continues
- At 100% (or `hard_stop: true`): blocks new calls with `BudgetExceededError`
- Reset daily at midnight UTC

### Setting Limits

```yaml
budget:
  daily_limit_usd: 5.00        # $5/day for production
  warn_at_percent: 75          # Earlier warning
  hard_stop: true              # Strict enforcement
```

---

## Routing Section

Controls how agents are selected.

```yaml
routing:
  prefer_local: false          # Prefer Ollama local models
  fallback_on_error: true      # Try next agent on failure
  max_cost_per_call_usd: 0.05  # Block expensive single calls
```

### Options

| Option | Default | Description |
|--------|---------|-------------|
| `prefer_local` | `false` | Try Ollama models first if available |
| `fallback_on_error` | `true` | Automatically try next agent on API error |
| `max_cost_per_call_usd` | `0.05` | Block single calls exceeding this cost |

---

## Handoff Section

Controls context transfer between dependent subtasks.

```yaml
handoff:
  cost_per_subtask_usd: 0.02         # Estimated cost per handoff
  context_window_percent: 75         # % of target agent's context to use
  max_subtask_seconds: 120           # Timeout per subtask
  compressor_agent: "mistral-small"  # Agent for context compression
```

### Context Compression

When a subtask depends on multiple previous results, Darwin:

1. Combines all dependency results
2. If exceeds `context_window_percent` of target agent's window:
   - Uses `compressor_agent` to summarize
   - Preserves URLs, names, numbers (smart truncation)
3. Passes compressed context to next subtask

### Compressor Agent

Should be:
- Fast (low latency)
- Cheap (free tier preferred)
- Good at summarization
- Small context window OK

Default: `mistral-small` (free, fast, good summarizer)

---

## Environment Variables

Darwin loads `.env` automatically. Create `.env` in project root:

```bash
# Required: at least one
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...
GEMINI_API_KEY=...
GROQ_API_KEY=gsk_...
NVIDIA_API_KEY=nvapi-...
MISTRAL_API_KEY=...
OPENROUTER_API_KEY=sk-or-...
CEREBRAS_API_KEY=...

# Local Ollama (no key needed)
OLLAMA_BASE_URL=http://localhost:11434
```

### Variable to Agent Mapping

| Env Var | Provider | Agents Enabled |
|---------|----------|----------------|
| `ANTHROPIC_API_KEY` | Anthropic | All `anthropic` agents |
| `OPENAI_API_KEY` | OpenAI | All `openai` agents |
| `GEMINI_API_KEY` | Google | All `gemini` agents |
| `GROQ_API_KEY` | Groq | All `groq` agents |
| `NVIDIA_API_KEY` | NVIDIA NIM | All `nvidia` agents |
| `CEREBRAS_API_KEY` | Cerebras | All `cerebras` agents |
| `MISTRAL_API_KEY` | Mistral | All `mistral` agents |
| `OPENROUTER_API_KEY` | OpenRouter | All `openrouter` agents |
| `OLLAMA_BASE_URL` | Ollama | All `ollama` agents |

!!! tip "More Keys = More Power"
    Each API key enables its provider's agents. More keys = more routing options, better fallbacks, more parallel capacity.

---

## Reloading Configuration

Darwin supports hot-reloading without restart:

```bash
# CLI
darwin agents --reload

# Interactive mode
→ reload
```

Or programmatically:

```python
darwin.registry.reload()
```

This re-reads `agents.yaml` and updates the agent registry instantly.

## Complete Example

See `config/agents.yaml.example` for a complete production-ready configuration with all providers and tiers configured.

---

## Next Steps

- [Quickstart](../quickstart.md) - Run your first task
- [Architecture](../concepts/architecture.md) - Understand the internals
- [Budget Management](../concepts/budget.md) - Deep dive on budget tracking