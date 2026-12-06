"""
Darwin Self-Modification Module

Enables agents to modify their own code and configuration through tools.
This implements the "Phase 2" self-modification capability from the roadmap.

Features:
- Code modification tools with validation
- Configuration hot-reloading
- Agent self-improvement loops
- Safe execution with rollback
"""

from darwin.self_modification.tools import (
    DarwinCodeModifier,
    DarwinConfigModifier,
    darwin_modify_code,
    darwin_modify_config,
    darwin_validate_change,
)
from darwin.self_modification.agent import SelfModifyingAgent
from darwin.self_modification.loops import ImprovementLoop, run_improvement_loop

__all__ = [
    "DarwinCodeModifier",
    "DarwinConfigModifier",
    "darwin_modify_code",
    "darwin_modify_config",
    "darwin_validate_change",
    "SelfModifyingAgent",
    "ImprovementLoop",
    "run_improvement_loop",
]