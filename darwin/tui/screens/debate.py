"""
Darwin TUI - Debate Screen
Structured debate with proponent, opponent, and judge.
"""

from __future__ import annotations

from textual.screen import Screen
from textual.widgets import Static, RichLog, Button, Label
from textual.containers import Container, Vertical, Horizontal
from textual.widgets import ProgressBar
from textual.reactive import reactive

from ..widgets import DebateView, StatusBar


class DebateScreen(Screen):
    """Structured debate screen with live updates."""

    BINDINGS = [
        ("space", "pause_resume", "Pause/Resume"),
        ("r", "add_round", "Add Round"),
        ("p", "show_proponent", "Proponent"),
        ("o", "show_opponent", "Opponent"),
        ("j", "show_judge", "Judge"),
        ("s", "show_synthesis", "Synthesis"),
        ("escape", "cancel", "Cancel"),
    ]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.darwin = self.app.darwin
        self._debate_running = False
        self._paused = False

    def compose(self):
        yield Container(
            Static("⚖️ Structured Debate - Proponent vs Opponent vs Judge", classes="screen-header"),
            Horizontal(
                # Proponent panel
                Vertical(
                    Static("✅ Proponent (FOR)", classes="debate-panel-title"),
                    Static("", id="proponent-view", classes="debate-panel"),
                    id="proponent-panel",
                    classes="debate-panel-container",
                ),
                # Opponent panel
                Vertical(
                    Static("❌ Opponent (AGAINST)", classes="debate-panel-title"),
                    Static("", id="opponent-view", classes="debate-panel"),
                    id="opponent-panel",
                    classes="debate-panel-container",
                ),
                # Judge panel
                Vertical(
                    Static("⚖️ Judge", classes="debate-panel-title"),
                    Static("", id="judge-view", classes="debate-panel"),
                    id="judge-panel",
                    classes="debate-panel-container",
                ),
                id="debate-panels",
            ),
            # Synthesis panel (initially hidden)
            Vertical(
                Static("🔄 Synthesis", classes="panel-title"),
                Static("", id="synthesis-view", classes="debate-panel"),
                id="synthesis-panel",
                classes="panel",
            ),
            # Control bar
            Horizontal(
                Button("▶️ Start Debate", id="btn-start", variant="success"),
                Button("⏸️ Pause (Space)", id="btn-pause", variant="warning", disabled=True),
                Button("➕ Add Round (r)", id="btn-add-round", variant="primary", disabled=True),
                Button("🔄 Synthesis (s)", id="btn-synthesis", variant="primary", disabled=True),
                Button("🛑 Stop (k)", id="btn-stop", variant="error", disabled=True),
                id="debate-action-bar",
                classes="action-bar",
            ),
            ProgressBar(id="debate-progress", show_eta=False),
            Static("", id="debate-status", classes="project-status"),
            id="debate-container",
        )

    async def on_mount(self):
        self.proponent_view = self.query_one("#proponent-view", Static)
        self.opponent_view = self.query_one("#opponent-view", Static)
        self.judge_view = self.query_one("#judge-view", Static)
        self.synthesis_view = self.query_one("#synthesis-panel > Static", Static)
        self.progress = self.query_one("#debate-progress", ProgressBar)
        self.status = self.query_one("#debate-status", Static)
        self.btn_start = self.query_one("#btn-start", Button)
        self.btn_pause = self.query_one("#btn-pause", Button)
        self.btn_add_round = self.query_one("#btn-add-round", Button)
        self.btn_synthesis = self.query_one("#btn-synthesis", Button)
        self.btn_stop = self.query_one("#btn-stop", Button)

        self.progress.visible = False
        self.query_one("#synthesis-panel > Static", Static).display = False

    async def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "btn-start":
            await self.start_debate()
        elif event.button.id == "btn-pause":
            self._paused = not self._paused
            self.query_one("#btn-pause", Button).label = "▶️ Resume" if self._paused else "⏸️ Pause"
        elif event.button.id == "btn-add-round":
            self._add_round()
        elif event.button.id == "btn-synthesis":
            self._show_synthesis()
        elif event.button.id == "btn-stop":
            self._stop_debate()

    async def start_debate(self):
        """Start a new debate."""
        # This would integrate with Darwin's debate engine
        self._debate_running = True
        self.btn_start.disabled = True
        self.btn_pause.disabled = False
        self.btn_add_round.disabled = False
        self.btn_stop.disabled = False
        self.query_one("#debate-progress", ProgressBar).visible = True

    def _add_round(self):
        """Add another debate round."""
        pass

    def _show_synthesis(self):
        """Show synthesis panel."""
        self.query_one("#synthesis-panel", Static).display = True

    def _stop_debate(self):
        """Stop the debate."""
        self._debate_running = False
        self.btn_start.disabled = False
        self.btn_pause.disabled = True
        self.btn_add_round.disabled = True
        self.btn_stop.disabled = True
        self.query_one("#debate-progress", ProgressBar).visible = False