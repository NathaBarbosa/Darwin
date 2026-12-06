"""
Darwin Project v2 - Multi-agent AI Orchestrator

A project manager that decomposes tasks, routes to optimal AI models,
executes in parallel, validates results, and synthesizes final output.
"""

# Core modules
from darwin.orchestrator.graph import build_darwin, DarwinOrchestrator
from darwin.agents.registry import AgentRegistry, AgentSpec
from darwin.budget.manager import TokenBudgetManager, BudgetExceededError
from darwin.agents.caller import AgentCaller

# Use importlib for lazy submodule loading to avoid circular imports
import importlib
import sys

__all__ = [
    "build_darwin",
    "DarwinOrchestrator",
    "AgentRegistry",
    "AgentSpec",
    "TokenBudgetManager",
    "BudgetExceededError",
    "AgentCaller",
    "langchain",
    "langflow",
    "debate",
    "tui",
]

__version__ = "2.0.0"


# Lazy submodule loading via importlib to avoid circular imports
def __getattr__(name: str):
    if name in ("langchain", "langflow", "debate", "tui"):
        # Use importlib to avoid triggering __getattr__ recursively
        module_name = f"darwin.{name}"
        if module_name not in sys.modules:
            importlib.import_module(module_name)
        return sys.modules[module_name]
    
    raise AttributeError(f"module 'darwin' has no attribute '{name}'")


def __dir__():
    return __all__