"""
Darwin TUI - Keybinding Manager
Manages keyboard shortcuts and commands.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Callable, Any
from enum import Enum


class KeyContext(Enum):
    """Context in which keybindings are active."""
    GLOBAL = "global"
    CHAT = "chat"
    PROJECT = "project"
    DEBATE = "debate"
    BUDGET = "budget"
    AGENTS = "agents"
    SETTINGS = "settings"
    HELP = "help"


@dataclass
class KeyBinding:
    """Single keybinding definition."""
    key: str
    action: str
    description: str
    context: KeyContext = KeyContext.GLOBAL
    handler: Optional[Callable] = None
    enabled: bool = True


class KeyBindingManager:
    """
    Manages all keybindings for the TUI.
    Supports context-aware keybindings and custom user bindings.
    """

    def __init__(self):
        self._bindings: Dict[str, List[KeyBinding]] = {}
        self._context = KeyContext.GLOBAL
        self._custom_bindings: Dict[str, KeyBinding] = {}
        self._initialize_default_bindings()

    def _initialize_default_bindings(self):
        """Initialize all default keybindings."""
        # Global bindings
        self._add_binding("ctrl+q", "quit", "Quit application", KeyContext.GLOBAL)
        self._add_binding("ctrl+c", "quit", "Quit (alt)", KeyContext.GLOBAL)
        self._add_binding("ctrl+r", "reload", "Reload configuration", KeyContext.GLOBAL)
        self._add_binding("ctrl+l", "clear_log", "Clear log", KeyContext.GLOBAL)
        self._add_binding("f1", "help", "Show help", KeyContext.GLOBAL)
        self._add_binding("?", "help", "Show help (alt)", KeyContext.GLOBAL)
        self._add_binding("escape", "cancel", "Cancel/Close modal", KeyContext.GLOBAL)

        # Screen switching
        self._add_binding("ctrl+1", "switch_screen(chat)", "Chat screen", KeyContext.GLOBAL)
        self._add_binding("ctrl+2", "switch_screen(project)", "Project screen", KeyContext.GLOBAL)
        self._add_binding("ctrl+3", "switch_screen(debate)", "Debate screen", KeyContext.GLOBAL)
        self._add_binding("ctrl+4", "switch_screen(budget)", "Budget screen", KeyContext.GLOBAL)
        self._add_binding("ctrl+5", "switch_screen(agents)", "Agents screen", KeyContext.GLOBAL)
        self._add_binding("ctrl+s", "switch_screen(settings)", "Settings screen", KeyContext.GLOBAL)
        self._add_binding("ctrl+h", "switch_screen(help)", "Help screen", KeyContext.GLOBAL)

        # Cat controls
        self._add_binding("ctrl+c", "toggle_cat", "Toggle cat panel", KeyContext.GLOBAL)
        self._add_binding("ctrl+shift+c", "toggle_cat_size", "Toggle cat size", KeyContext.GLOBAL)

        # Chat-specific
        self._add_binding("enter", "submit", "Send message", KeyContext.CHAT)
        self._add_binding("shift+enter", "newline", "New line", KeyContext.CHAT)
        self._add_binding("ctrl+p", "history_prev", "Previous history", KeyContext.CHAT)
        self._add_binding("ctrl+n", "history_next", "Next history", KeyContext.CHAT)
        self._add_binding("ctrl+e", "edit_last", "Edit last message", KeyContext.CHAT)
        self._add_binding("tab", "autocomplete", "Autocomplete", KeyContext.CHAT)
        self._add_binding("up", "history_prev", "Previous history", KeyContext.CHAT)
        self._add_binding("down", "history_next", "Next history", KeyContext.CHAT)
        self._add_binding("ctrl+l", "clear_log", "Clear log", KeyContext.CHAT)

        # Project-specific
        self._add_binding("y", "approve_plan", "Approve plan", KeyContext.PROJECT)
        self._add_binding("n", "reject_plan", "Reject plan", KeyContext.PROJECT)
        self._add_binding("e", "edit_plan", "Edit plan", KeyContext.PROJECT)
        self._add_binding("space", "pause_resume", "Pause/Resume", KeyContext.PROJECT)
        self._add_binding("r", "retry_failed", "Retry failed", KeyContext.PROJECT)
        self._add_binding("k", "kill_task", "Kill task", KeyContext.PROJECT)
        self._add_binding("d", "toggle_deps", "Toggle dependencies", KeyContext.PROJECT)

        # Debate-specific
        self._add_binding("space", "pause_resume", "Pause/Resume", KeyContext.DEBATE)
        self._add_binding("r", "add_round", "Add round", KeyContext.DEBATE)
        self._add_binding("p", "show_proponent", "Show proponent", KeyContext.DEBATE)
        self._add_binding("o", "show_opponent", "Show opponent", KeyContext.DEBATE)
        self._add_binding("j", "show_judge", "Show judge", KeyContext.DEBATE)
        self._add_binding("s", "show_synthesis", "Show synthesis", KeyContext.DEBATE)

        # Budget-specific
        self._add_binding("r", "refresh", "Refresh data", KeyContext.BUDGET)
        self._add_binding("d", "details", "Show details", KeyContext.BUDGET)

        # Agents-specific
        self._add_binding("r", "reload", "Reload agents", KeyContext.AGENTS)
        self._add_binding("a", "add_agent", "Add agent", KeyContext.AGENTS)
        self._add_binding("e", "edit_agent", "Edit agent", KeyContext.AGENTS)
        self._add_binding("d", "disable_agent", "Disable agent", KeyContext.AGENTS)

    def _add_binding(self, key: str, action: str, description: str, context: KeyContext):
        """Add a default keybinding."""
        binding = KeyBinding(
            key=key,
            action=action,
            description=description,
            context=context,
        )
        if context not in self._bindings:
            self._bindings[context] = []
        self._bindings[context].append(binding)

    def set_context(self, context: KeyContext):
        """Set current context."""
        self._context = context

    def get_bindings(self, context: Optional[KeyContext] = None) -> List[KeyBinding]:
        """Get all bindings for a context (including global)."""
        context = context or self._context
        bindings = self._bindings.get(KeyContext.GLOBAL, []).copy()
        bindings.extend(self._bindings.get(context, []))
        return bindings

    def get_binding(self, key: str, context: Optional[KeyContext] = None) -> Optional[KeyBinding]:
        """Get specific binding."""
        for binding in self.get_bindings(context):
            if binding.key == key and binding.enabled:
                return binding
        return None

    def add_custom_binding(self, key: str, action: str, description: str, context: KeyContext = KeyContext.GLOBAL):
        """Add a custom user-defined binding."""
        binding = KeyBinding(key=key, action=action, description=description, context=context)
        self._custom_bindings[f"{context.value}:{key}"] = binding
        
        if context not in self._bindings:
            self._bindings[context] = []
        self._bindings[context].append(binding)

    def remove_binding(self, key: str, context: KeyContext):
        """Remove a binding."""
        if context in self._bindings:
            self._bindings[context] = [b for b in self._bindings[context] if b.key != key]
        custom_key = f"{context.value}:{key}"
        if custom_key in self._custom_bindings:
            del self._custom_bindings[custom_key]

    def get_help_text(self, context: Optional[KeyContext] = None) -> str:
        """Generate help text for keybindings."""
        bindings = self.get_bindings(context)
        if not bindings:
            return "No keybindings available."

        lines = [f"Keybindings for {context.value if context else 'global'} context:\n"]
        for binding in sorted(bindings, key=lambda b: b.key):
            if binding.enabled:
                lines.append(f"  {binding.key:<20} {binding.description}")
        return "\n".join(lines)

    def export_bindings(self) -> Dict[str, List[Dict]]:
        """Export all bindings as dictionary."""
        result = {}
        for context, bindings in self._bindings.items():
            result[context.value] = [
                {
                    "key": b.key,
                    "action": b.action,
                    "description": b.description,
                    "enabled": b.enabled,
                }
                for b in bindings
            ]
        return result

    def import_bindings(self, data: Dict[str, List[Dict]]):
        """Import bindings from dictionary."""
        for context_str, bindings in data.items():
            context = KeyContext(context_str)
            if context not in self._bindings:
                self._bindings[context] = []
            for b in bindings:
                binding = KeyBinding(**b)
                self._bindings[context].append(binding)


# Default instance
default_keybindings = KeyBindingManager()