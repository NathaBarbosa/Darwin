# Quickstart Guide

This guide walks you through your first tasks with Darwin.

## 1. Basic Chat

Darwin's simplest mode — direct response with a single agent.

```bash
darwin chat "What is the capital of France?"
```

```
Paris is the capital and most populous city of France...
```

### With Python Execution

```bash
darwin chat "Calculate fibonacci(30)"
```

Darwin detects Python code in the response, executes it, and returns the result.

### With Web Search

```bash
darwin chat "What's the latest version of Python?"
```

Darwin detects search intent, searches the web, and includes sources.

---

## 2. Project Manager (Full Workflow)

For complex tasks, use Project Manager mode:

```bash
darwin project "Create a REST API with FastAPI for todo management with CRUD operations"
```

### What Happens

1. **Briefing** - Task received
2. **Planning** - Decomposes into subtasks with dependencies
3. **Approval** - You review and approve the plan
4. **Execution** - Runs subtasks in parallel batches
5. **Validation** - Each artifact validated (code, text, data)
6. **Delivery** - Synthesizes final result

### Example Output

```
[Darwin] Tarefa recebida: Create a REST API with FastAPI for todo management...
[Darwin] Criando plano de projeto...

╔═══════════════════════════════════════════════════════════╗
  PLANO DE PROJETO: proj_abc123
╚═══════════════════════════════════════════════════════════╝
  1. Design API endpoints (parallel)
  2. Create data models (parallel)
  3. Implement CRUD endpoints
  4. Add validation & error handling
  5. Write tests
  6. Generate documentation
  
  Aprovar plano? [s] Sim  [n] Não / revisar  [q] Cancelar
```

---

## 3. Structured Debate

For critical decisions, use the Debate pattern:

```bash
darwin debate "Should we migrate from monolith to microservices?" --rounds 3
```

### How It Works

| Role | Agent | Task |
|------|-------|------|
| **Proponent** | Premium agent | Argues FOR the proposition |
| **Opponent** | Premium agent | Argues AGAINST the proposition |
| **Judge** | Premium agent | Evaluates both, decides |

### Output

```
╔══════════════════════════════════════════════════════════╗
  DEBATE RESULT
╚══════════════════════════════════════════════════════════╝

Proposição: Should we migrate from monolith to microservices?

🏆 DECISÃO: SYNTHESIS (confiança: 78%)

📝 RAZÃO:
The migration offers benefits but carries significant risk. 
A phased approach with strangler fig pattern is recommended.

🔑 FATORES DECISIVOS:
  • Team experience with distributed systems
  • Current monolith stability
  • Deployment infrastructure readiness

✅ PONTOS FORTES DO DEFENSOR:
  • Scalability for future growth
  • Technology flexibility per service

❌ PONTOS FORTES DO OPOSITOR:
  • Operational complexity increase
  • Distributed system debugging challenges

🔄 PROPOSTA DE SÍNTESE:
Adopt modular monolith first, then extract services 
incrementally using strangler fig pattern.

💰 Custo total: $0.0023 | ⏱️ Duração: 12.4s
```

---

## 4. Budget & Agents

```bash
# Show budget status
darwin budget

# Show budget with recent usage
darwin budget --details

# List all agents
darwin agents --list

# Reload agents after config change
darwin agents --reload
```

### Budget Output

```
{
  "daily_limit_usd": 0.5,
  "spent_usd": 0.0234,
  "remaining_usd": 0.4766,
  "percent_used": 4.68,
  "warn_at_percent": 80,
  "hard_stop": true
}
```

### Agents Output

```
ID                     Provider       Tier       Capabilities                              $/1k in
-----------------------------------------------------------------------------------------
groq-gpt-oss-120b      groq           standard   reason,code,plan,summarize,qa,...         0.00000
nvidia-llama4          nvidia         premium    reason,code,plan,summarize,qa,...         0.00000
nvidia-deepseek        nvidia         premium    reason,code,summarize,qa,debate           0.00000
groq-llama-3.3-70b     groq           standard   reason,code,plan,summarize,qa,...         0.00000
mistral-small          mistral        economy    reason,code,plan,summarize,qa,...         0.00000
...
```

---

## 4. Interactive Mode

```bash
darwin
```

```
Darwin Project v2
Modo CHAT por padrão. Use /projeto <tarefa> para acionar o GP completo.
Comandos: budget · agentes · reload · sair

→ What is quantum computing?
[Darwin response...]

→ /projeto Create a CLI tool for file organization
[Darwin] Modo projeto ativado...
[Planning...]

→ budget
{...}

→ agentes
[Agent table...]

→ reload
Agentes recarregados.

→ sair
Encerrando.
```

---

## 5. Configuration

Edit `config/agents.yaml` to customize:

```yaml
agents:
  my-custom-agent:
    provider: openai
    model: gpt-4o
    capabilities: [reason, code, qa]
    cost_per_1k_input: 0.0025
    cost_per_1k_output: 0.01
    context_window: 128000
    priority: 1
    tier: standard

budget:
  daily_limit_usd: 1.0
  warn_at_percent: 80
  hard_stop: true

routing:
  prefer_local: false
  fallback_on_error: true
  max_cost_per_call_usd: 0.10

handoff:
  cost_per_subtask_usd: 0.02
  context_window_percent: 75
  max_subtask_seconds: 120
  compressor_agent: "mistral-small"
```

Then reload:

```bash
darwin agents --reload
# Or in interactive mode: reload
```

---

## 🎯 Next Steps

- [Basic Chat Example](../examples/basic-chat.md)
- [Project Manager Example](../examples/project-manager.md)
- [Code Generation Example](../examples/code-generation.md)
- [Debate Example](../examples/debate.md)
- [Configuration Guide](configuration.md)