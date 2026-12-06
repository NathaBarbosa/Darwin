"""
Darwin TUI - Input Bar Widget
Text area with history, autocomplete, and slash commands.
"""

from __future__ import annotations

from textual.widgets import Input, TextArea
from textual.widgets import Static
from textual.containers import Container, Horizontal
from textual.reactive import reactive
from textual.message import Message
from textual.events import Key
from textual.widgets import Button


class InputBar(TextArea):
    """
    Enhanced input bar with history, autocomplete, and slash commands.
    """

    DEFAULT_CSS = """
    InputBar {
        height: 3;
        border: solid $primary;
        background: $surface;
        padding: 0 1;
    }

    InputBar:focus {
        border: solid $accent;
    }

    InputBar .placeholder {
        color: $text-muted;
    }
    """

    # Slash commands
    SLASH_COMMANDS = {
        "help": "Show help",
        "projeto": "Start project mode",
        "chat": "Force chat mode",
        "budget": "Show budget",
        "agents": "List agents",
        "reload": "Reload config",
        "theme": "Change theme",
        "cat": "Toggle cat",
        "clear": "Clear screen",
        "projeto": "Start project (alias)",
    }

    def __init__(self, *args, placeholder: str = "Type a message...", **kwargs):
        super().__init__(*args, **kwargs)
        self.placeholder = placeholder
        self.show_line_numbers = False
        self.tab_behavior = "indent"
        self._history = []
        self._history_index = -1

    async def on_key(self, event: Key):
        """Handle key events."""
        if event.key == "enter" and not event.shift:
            # Submit on Enter (not Shift+Enter)
            event.prevent_default()
            self.post_message(self.Submitted(self.text))
        elif event.key == "up":
            await self._history_prev()
        elif event.key == "down":
            await self._history_next()
        elif event.key == "tab":
            await self._autocomplete()
        elif event.key == "escape":
            self.clear()

    async def _history_prev(self):
        """Navigate to previous history item."""
        if self._history and self._history_index > 0:
            self._history_index -= 1
            self.text = self._history[self._history_index]
            self.cursor_position = len(self.text)

    async def _history_next(self):
        """Navigate to next history item."""
        if self._history and self._history_index < len(self._history) - 1:
            self._history_index += 1
            self.text = self._history[self._history_index]
            self.cursor_position = len(self.text)
        elif self._history_index == len(self._history) - 1:
            self._history_index = len(self._history)
            self.clear()

    async def _autocomplete(self):
        """Handle tab autocomplete for slash commands."""
        text = self.text
        if text.startswith("/"):
            # Find matching commands
            prefix = text[1:]
            matches = [cmd for cmd in self.SLASH_COMMANDS if cmd.startswith(prefix)]
            if matches:
                # Use first match
                self.text = f"/{matches[0]} "
                self.cursor_position = len(self.text)

    def on_mount(self):
        self.border_title = "Input"

    class Submitted(Message):
        """Message sent when input is submitted."""
        def __init__(self, value: str):
            super().__init__()
            self.value = value