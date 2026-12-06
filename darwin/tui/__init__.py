"""
Darwin TUI - Terminal User Interface Package

Orange Tabby Cat Edition - A beautiful TUI for Darwin AI Orchestrator.
"""

from .app import DarwinTUI, cat_demo
from .cat import CatWidget, CatAnimator, AnimationConfig, CatState
from .screens import (
    ChatScreen, ProjectScreen, DebateScreen, 
    BudgetScreen, AgentsScreen, SettingsScreen, HelpScreen
)
from .widgets import (
    ChatLog, InputBar, StatusBar, 
    PlanView, ExecutionLog, DebateView
)
from .keybindings import KeyBindingManager, KeyContext
from .themes import AVAILABLE_THEMES, THEME_DEFINITIONS

__all__ = [
    "DarwinTUI",
    "cat_demo",
    "CatWidget",
    "CatAnimator",
    "AnimationConfig",
    "CatState",
    "ChatScreen",
    "ProjectScreen",
    "DebateScreen",
    "BudgetScreen",
    "AgentsScreen",
    "SettingsScreen",
    "HelpScreen",
    "ChatLog",
    "InputBar",
    "StatusBar",
    "PlanView",
    "ExecutionLog",
    "DebateView",
    "KeyBindingManager",
    "KeyContext",
    "AVAILABLE_THEMES",
    "THEME_DEFINITIONS",
]

__version__ = "0.1.0"