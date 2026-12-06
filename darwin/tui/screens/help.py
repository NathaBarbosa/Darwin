"""
Darwin TUI - Help Screen
Keyboard shortcuts and command reference.
"""

from __future__ import annotations

from textual.screen import Screen
from textual.widgets import Static, DataTable, Label
from textual.containers import Container, Vertical
from textual.widgets import TabbedContent, TabPane

from ..widgets import StatusBar


class HelpScreen(Screen):
    """Help and keyboard shortcuts reference."""

    BINDINGS = [
        ("escape", "back", "Back"),
    ]

    def compose(self):
        yield Container(
            Static("❓ Help & Keyboard Shortcuts", classes="screen-header"),
            TabbedContent(
                TabPane(
                    "Global Keys",
                    Vertical(
                        self._make_key_table([
                            ("Ctrl+1", "Chat Screen"),
                            ("Ctrl+2", "Project Manager"),
                            ("Ctrl+3", "Debate"),
                            ("Ctrl+4", "Budget"),
                            ("Ctrl+5", "Agents"),
                            ("Ctrl+S", "Settings"),
                            ("Ctrl+Q", "Quit"),
                            ("Ctrl+R", "Reload Config"),
                            ("Ctrl+L", "Clear Log"),
                            ("F1 / ?", "This Help"),
                            ("Esc", "Cancel/Close Modal"),
                        ]),
                    ),
                    id="tab-global",
                    classes="help-pane",
                ),
                TabPane(
                    "Chat Keys",
                    Vertical(
                        self._make_key_table([
                            ("Enter", "Send Message"),
                            ("Shift+Enter", "New Line"),
                            ("Ctrl+P", "Previous History"),
                            ("Ctrl+N", "Next History"),
                            ("Ctrl+E", "Edit Last Message"),
                            ("Tab", "Auto-complete"),
                            ("↑/↓", "Scroll Log"),
                            ("/command", "Slash Commands"),
                        ]),
                    ),
                    id="tab-chat",
                    classes="help-pane",
                ),
                TabPane(
                    "Project Keys",
                    Vertical(
                        self._make_key_table([
                            ("Y", "Approve Plan"),
                            ("N", "Reject Plan"),
                            ("E", "Edit Plan"),
                            ("Space", "Pause/Resume"),
                            ("R", "Retry Failed"),
                            ("K", "Kill Task"),
                            ("D", "Toggle Dependencies"),
                        ]),
                    ),
                    id="tab-project",
                    classes="help-pane",
                ),
                TabPane(
                    "Debate Keys",
                    Vertical(
                        self._make_key_table([
                            ("Space", "Pause/Resume"),
                            ("R", "Add Round"),
                            ("P", "Show Proponent"),
                            ("O", "Show Opponent"),
                            ("J", "Show Judge"),
                            ("S", "Show Synthesis"),
                        ]),
                    ),
                    id="tab-debate",
                    classes="help-pane",
                ),
                TabPane(
                    "Slash Commands",
                    Vertical(
                        self._make_key_table([
                            ("/help", "Show this help"),
                            ("/projeto <task>", "Start project mode"),
                            ("/chat <msg>", "Force chat mode"),
                            ("/budget", "Show budget"),
                            ("/agents", "List agents"),
                            ("/reload", "Reload config"),
                            ("/theme <name>", "Change theme"),
                            ("/cat on|off", "Toggle cat"),
                            ("/cat size", "Toggle cat size"),
                            ("/clear", "Clear screen"),
                        ]),
                    ),
                    id="tab-commands",
                    classes="help-pane",
                ),
                id="help-tabs",
            ),
            id="help-container",
        )

    def _make_key_table(self, rows):
        """Create a DataTable with keybindings."""
        table = DataTable()
        table.add_columns("Key", "Action")
        table.zebra_stripes = True
        for key, action in rows:
            table.add_row(key, action)
        return table