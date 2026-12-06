"""
Darwin TUI - Chat Screen
Quick Q&A mode with code execution and web search.
"""

from __future__ import annotations

import asyncio
from textual.screen import Screen
from textual.widgets import Static, RichLog, Input, Label
from textual.containers import Container, Vertical, Horizontal
from textual.widgets import Button
from textual.reactive import reactive
from textual.message import Message
from textual.events import Key

from ..widgets import ChatLog, InputBar, StatusBar
from ..cat import CatState


class ChatScreen(Screen):
    """Chat mode screen for quick Q&A."""

    BINDINGS = [
        ("escape", "cancel_input", "Cancel"),
        ("ctrl+p", "history_prev", "Previous"),
        ("ctrl+n", "history_next", "Next"),
        ("ctrl+e", "edit_last", "Edit Last"),
        ("ctrl+l", "clear_log", "Clear"),
    ]

    def __init__(self, darwin=None, initial_task: str = "", **kwargs):
        super().__init__(**kwargs)
        self.darwin = darwin
        self.initial_task = initial_task
        self._history = []
        self._history_index = -1
        self._pending_task = None

    def compose(self):
        yield Container(
            # Header
            Static("💬 Chat Mode - Quick Q&A", classes="screen-header"),
            # Chat log
            ChatLog(id="chat-log"),
            # Status line
            Static("", id="chat-status", classes="chat-status"),
            # Input bar
            InputBar(id="input-bar", placeholder="Ask me anything... (Shift+Enter for new line)"),
            id="chat-container",
        )

    async def on_mount(self):
        self.chat_log = self.query_one("#chat-log", ChatLog)
        self.input_bar = self.query_one("#input-bar", InputBar)
        self.status = self.query_one("#chat-status", Static)
        self.input_bar.focus()
        self._update_status()
        
        # Process initial task if provided
        if self.initial_task:
            self.input_bar.text = self.initial_task
            await self._process_message(self.initial_task)

    def _update_status(self):
        """Update status line."""
        if self.darwin:
            budget = self.darwin.budget.summary()
            model = getattr(self.darwin.caller, 'default_model', 'unknown') if hasattr(self.darwin, 'caller') else 'auto'
            self.status.update(
                f"🤖 Model: {model}  |  💰 Budget: ${budget.get('spent_usd', 0):.4f}/${budget.get('daily_limit_usd', 0):.2f}  |  💡 /help for commands"
            )

    async def on_input_bar_submitted(self, event: InputBar.Submitted):
        """Handle message submission."""
        message = event.value.strip()
        if not message:
            return

        # Add to history
        self._history.append(message)
        self._history_index = len(self._history)

        # Display user message
        self.chat_log.add_user_message(message)

        # Clear input
        self.input_bar.clear()

        # Process with Darwin
        await self._process_message(message)

    async def _process_message(self, message: str):
        """Process message through Darwin."""
        self.chat_log.add_assistant_message("🐱 Thinking...", streaming=True)

        try:
            # Run Darwin in background
            if self.darwin:
                result = await asyncio.get_event_loop().run_in_executor(
                    None, self.darwin.chat_response, message
                )

                # Update with result
                self.chat_log.update_last_message(result)
            else:
                self.chat_log.update_last_message("Darwin not initialized. Run `darwin-tui` from project root.")

        except Exception as e:
            self.chat_log.update_last_message(f"[red]Error: {e}[/red]")

        # Update status
        self._update_status()

    async def action_cancel_input(self):
        """Cancel current input."""
        self.input_bar.clear()

    async def action_history_prev(self):
        """Navigate to previous history item."""
        if self._history and self._history_index > 0:
            self._history_index -= 1
            self.input_bar.value = self._history[self._history_index]
            self.input_bar.cursor_position = len(self.input_bar.value)

    async def action_history_next(self):
        """Navigate to next history item."""
        if self._history and self._history_index < len(self._history) - 1:
            self._history_index += 1
            self.input_bar.value = self._history[self._history_index]
            self.input_bar.cursor_position = len(self.input_bar.value)
        elif self._history_index == len(self._history) - 1:
            self._history_index = len(self._history)
            self.input_bar.clear()

    async def action_edit_last(self):
        """Edit last message."""
        if self._history:
            last = self._history.pop()
            self.input_bar.value = last
            self.input_bar.cursor_position = len(last)

    async def action_clear_log(self):
        """Clear chat log."""
        self.chat_log.clear()