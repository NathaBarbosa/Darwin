"""
Darwin TUI - Chat Log Widget
Rich log with syntax highlighting and streaming support.
"""

from __future__ import annotations

from textual.widgets import RichLog
from textual.widgets import Static
from textual.containers import Container
from textual.widgets import Markdown
from textual.widgets import MarkdownViewer
from textual.widgets import TextArea
from textual.reactive import reactive
from textual.message import Message
from textual.events import Click

from textual.widgets import RichLog


class ChatLog(RichLog):
    """
    Enhanced chat log with syntax highlighting, streaming, and message management.
    """

    DEFAULT_CSS = """
    ChatLog {
        height: 1fr;
        border: solid $primary;
        background: $surface;
        padding: 1;
        overflow-y: auto;
    }

    ChatLog .user-message {
        color: $text;
        background: $primary-lighten-2;
        padding: 0 1;
        margin: 1 0;
        text-style: bold;
    }

    ChatLog .assistant-message {
        color: $text;
        background: $surface-lighten-1;
        padding: 0 1;
        margin: 1 0;
    }

    ChatLog .system-message {
        color: $text-muted;
        background: $surface-darken-1;
        padding: 0 1;
        margin: 1 0;
        text-style: italic;
    }

    ChatLog .error-message {
        color: $error;
        background: $error-lighten-2;
        padding: 0 1;
        margin: 1 0;
        text-style: bold;
    }

    ChatLog .streaming-indicator {
        color: $warning;
        text-style: blink;
    }
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._streaming_message_id = None
        self._streaming_content = ""
        self._auto_scroll = True

    def add_user_message(self, content: str):
        """Add a user message."""
        self.write(f"[bold cyan]You:[/bold cyan] {content}", classes="user-message")

    def add_assistant_message(self, content: str, streaming: bool = False):
        """Add an assistant message."""
        if streaming:
            self._streaming_message_id = len(self.lines)
            self._streaming_content = content
            self.write(f"[bold green]🐱:[/bold green] {content} [yellow]▊[/yellow]", classes="assistant-message streaming")
        else:
            self.write(f"[bold green]🐱:[/bold green] {content}", classes="assistant-message")

    def update_last_message(self, content: str):
        """Update the last message (for streaming)."""
        if self.lines:
            # Remove the last line and add updated content
            self.lines.pop()
            self.write(f"[bold green]🐱:[/bold green] {content}", classes="assistant-message")

    def add_system_message(self, content: str):
        """Add a system message."""
        self.write(f"[dim]System: {content}[/dim]", classes="system-message")

    def add_error_message(self, content: str):
        """Add an error message."""
        self.write(f"[red]Error: {content}[/red]", classes="error-message")

    def add_code_block(self, code: str, language: str = "python"):
        """Add a syntax-highlighted code block."""
        self.write(f"```{language}\n{code}\n```")

    def clear(self):
        """Clear the log."""
        super().clear()

    def toggle_auto_scroll(self):
        """Toggle auto-scroll."""
        self._auto_scroll = not self._auto_scroll