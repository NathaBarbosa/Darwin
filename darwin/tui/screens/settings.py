"""
Darwin TUI - Settings Screen
Configuration, themes, keybindings.
"""

from __future__ import annotations

from textual.screen import Screen
from textual.widgets import Static, Button, Select, Input, Checkbox, Label
from textual.containers import Container, Vertical, Horizontal
from textual.widgets import Select, Input, Checkbox, Label
from textual.containers import Container, Vertical, Horizontal

from ..widgets import StatusBar
from ..themes import AVAILABLE_THEMES


class SettingsScreen(Screen):
    """Settings and configuration screen."""

    BINDINGS = [
        ("escape", "back", "Back"),
    ]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.darwin = self.app.darwin

    def compose(self):
        yield Container(
            Static("⚙️ Settings & Configuration", classes="screen-header"),
            Vertical(
                Static("🎨 Theme:", classes="setting-label"),
                Select(
                    [(name, name) for name in AVAILABLE_THEMES],
                    id="theme-select",
                    prompt="Select theme",
                    value="default",
                ),
                classes="settings-pane",
            ),
            Vertical(
                Static("🌐 Language:", classes="setting-label"),
                Select(
                    [("English", "en"), ("Português", "pt")],
                    id="lang-select",
                    value="en",
                ),
                classes="settings-pane",
            ),
            Vertical(
                Checkbox("Auto-save session", id="auto-save", value=True),
                Checkbox("Show line numbers", id="line-numbers", value=True),
                Checkbox("Word wrap", id="word-wrap", value=True),
                classes="settings-pane",
            ),
            Vertical(
                Static("🐱 Cat Settings:", classes="setting-label"),
                Static("Cat Size:", classes="setting-label"),
                Select(
                    [("Small (status bar)", "small"), ("Large (panel)", "large")],
                    id="cat-size-select",
                    value="small",
                ),
                Checkbox("Enable animations", id="cat-animations", value=True),
                Checkbox("Auto-sleep after 30s idle", id="cat-sleep", value=True),
                Checkbox("Enable petting", id="cat-petting", value=True),
                Label("Idle timeout (seconds):"),
                Input(placeholder="30", id="cat-idle-timeout", type="number"),
                classes="settings-pane",
            ),
            Vertical(
                Static("🎨 Theme:", classes="setting-label"),
                Select(
                    [(name, name) for name in AVAILABLE_THEMES],
                    id="theme-detail-select",
                    prompt="Select theme",
                    value="default",
                ),
                Label("Custom CSS:"),
                Static("/* Enter custom CSS here */", id="custom-css-preview", classes="css-preview"),
            ),
            Vertical(
                Label("Keybindings:"),
                Static("Keybinding Editor (coming soon)"),
            ),
            Vertical(
                Checkbox("Debug mode", id="debug-mode", value=False),
                Checkbox("Verbose logging", id="verbose-logging", value=False),
                Label("Log level:"),
                Select(
                    [("DEBUG", "DEBUG"), ("INFO", "INFO"), ("WARNING", "WARNING"), ("ERROR", "ERROR")],
                    id="log-level-select",
                    value="INFO",
                ),
                Label("Config file path:"),
                Input(placeholder="~/.config/darwin/tui.yaml", id="config-path"),
            ),
            Horizontal(
                Button("💾 Save", id="btn-save", variant="success"),
                Button("🔄 Reset to Defaults", id="btn-reset", variant="warning"),
                Button("📁 Export Config", id="btn-export", variant="primary"),
                Button("📂 Import Config", id="btn-import", variant="default"),
                id="settings-actions",
                classes="action-bar",
            ),
            id="settings-container",
        )

    async def on_mount(self):
        pass

    async def on_button_pressed(self, event):
        if event.button.id == "btn-save":
            self._save_settings()
        elif event.button.id == "btn-reset":
            self._reset_defaults()
        elif event.button.id == "btn-export":
            self._export_config()
        elif event.button.id == "btn-import":
            self._import_config()

    def _save_settings(self):
        """Save settings to config file."""
        pass

    def _reset_defaults(self):
        """Reset to default settings."""
        pass

    def _export_config(self):
        """Export config to file."""
        pass

    def _import_config(self):
        """Import config from file."""
        pass