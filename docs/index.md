# Darwin AI Orchestrator

<div class="result" markdown>

![Darwin Logo](assets/darwin-logo.png){ width="200" align=right }

**Darwin** is a multi-agent AI orchestrator that acts as an **automated Project Manager**: it receives a natural language task, decomposes it into subtasks, routes each to the optimal AI model, executes in parallel when possible, validates results, and delivers a final synthesis — all while managing token budget and costs in real-time.

</div>

## 🚀 Key Features

<div class="grid cards" markdown>

- :material-robot-outline:{ .lg .middle } **Multi-Provider Orchestration**
    
    Routes tasks to 9 providers (Anthropic, OpenAI, Gemini, Groq, NVIDIA, Cerebras, Mistral, OpenRouter, Ollama) based on capability and cost tier.

- :material-account-group-outline:{ .lg .middle } **Debate Pattern**
    
    Critical decisions use structured debates: Proponent argues FOR, Opponent argues AGAINST, Judge decides — with multi-round rebuttals.

- :material-chart-line:{ .lg .middle } **Real-Time Budget Tracking**
    
    Tracks tokens and costs per agent, per day, per session. Hard stops at limits. Warns at thresholds.

- :material-code-braces:{ .lg .middle } **LangChain Native**
    
    All agents as `BaseChatModel`, tools as `BaseTool`, memory as `BaseMemory`, workflows as `Runnable`.

- :material-view-dashboard:{ .lg .middle } **LangFlow Visual Builder**
    
    Drag-and-drop flows with 9 custom components and 6 pre-built templates for common workflows.

- :material-eye-outline:{ .lg .middle } **Observability**
    
    LangSmith tracing, metrics collection, cost tracking, Prometheus export, real-time dashboard.

- :material-wrench:{ .lg .middle } **Self-Modification**
    
    Agents can modify their own code and config with AST validation, syntax checking, and rollback.

</div>

## 🎯 Quick Start

```bash
# Install
pip install darwin-ai[all]

# Configure API keys
cp config/agents.yaml.example config/agents.yaml
# Edit config/agents.yaml with your keys

# Run
darwin chat "What is the capital of France?"
darwin project "Build a REST API for todo management"
darwin debate "Should we adopt microservices?"
```

## 📚 Documentation

| Section | Description |
|---------|-------------|
| [Getting Started](getting-started/installation.md) | Installation, configuration, first run |
| [Core Concepts](concepts/architecture.md) | Architecture, agents, routing, budget, validation |
| [Integrations](integrations/langchain.md) | LangChain, LangFlow, Debate, Observability, Self-Modification |
| [CLI Reference](cli/overview.md) | All commands and options |
| [API Reference](api/darwin.md) | Complete API documentation |
| [Examples](examples/basic-chat.md) | Basic chat, project manager, code generation, research, data analysis, debate |

## 🤝 Community

- [GitHub](https://github.com/NathaBarbosa/Darwin) - Source code & issues
- [Discord](https://discord.gg/darwin) - Community chat (coming soon)
- [PyPI](https://pypi.org/project/darwin-ai/) - Package releases

## 📄 License

MIT License - see [LICENSE](https://github.com/NathaBarbosa/Darwin/blob/main/LICENSE) for details.

---

<div class="result" markdown>

**Darwin v2.0.0** — Built with :material-heart: by [Nathan Barbosa](https://github.com/NathaBarbosa)

</div>