"""
Darwin TUI - Debate View Widget
Displays debate progress with proponent, opponent, and judge views.
"""

from __future__ import annotations

from textual.widget import Widget
from textual.widgets import Static, RichLog, Label, Button
from textual.containers import Container, Vertical, Horizontal
from textual.reactive import reactive
from textual.message import Message


class DebateView(Widget):
    """
    Debate view showing proponent, opponent, and judge arguments.
    """

    DEFAULT_CSS = """
    DebateView {
        height: 1fr;
        border: solid $primary;
        background: $surface;
        padding: 1;
    }

    DebateView .proponent { color: $success; }
    DebateView .opponent { color: $error; }
    DebateView .judge { color: $warning; }
    DebateView .synthesis { color: $primary; }
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._proponent_log = None
        self._opponent_log = None
        self._judge_log = None
        self._synthesis_log = None

    def compose(self):
        yield Horizontal(
            # Proponent
            Vertical(
                Label("✅ Proponent (FOR)", classes="debate-title"),
                RichLog(id="proponent-log", classes="debate-log proponent"),
                classes="debate-panel",
            ),
            # Opponent
            Vertical(
                Label("❌ Opponent (AGAINST)", classes="debate-title"),
                RichLog(id="opponent-log", classes="debate-log opponent"),
                classes="debate-panel",
            ),
            # Judge
            Vertical(
                Label("⚖️ Judge", classes="debate-title"),
                RichLog(id="judge-log", classes="debate-log judge"),
                classes="debate-panel",
            ),
            # Synthesis
            Vertical(
                Label("🔄 Synthesis", classes="debate-title"),
                RichLog(id="synthesis-log", classes="debate-log synthesis"),
                classes="debate-panel",
                id="synthesis-panel",
            ),
            id="debate-panels",
        )

    def on_mount(self):
        self._proponent_log = self.query_one("#proponent-log", RichLog)
        self._opponent_log = self.query_one("#opponent-log", RichLog)
        self._judge_log = self.query_one("#judge-log", RichLog)
        self._synthesis_log = self.query_one("#synthesis-log", RichLog)
        self.query_one("#synthesis-panel").display = False

    def log_proponent(self, content: str, round_num: int = 1):
        """Log proponent argument."""
        self._proponent_log.write(f"[bold green]Round {round_num}[/bold green]\n{content}", classes="proponent")

    def log_opponent(self, content: str, round_num: int = 1):
        """Log opponent argument."""
        self._opponent_log.write(f"[bold red]Round {round_num}[/bold red]\n{content}", classes="opponent")

    def log_judge(self, content: str, round_num: int = 1):
        """Log judge decision."""
        self._judge_log.write(f"[bold yellow]Round {round_num}[/bold yellow]\n{content}", classes="judge")

    def log_synthesis(self, content: str):
        """Log synthesis."""
        self._synthesis_log.write(content, classes="synthesis")
        self.query_one("#synthesis-panel").display = True

    def set_round(self, round_num: int):
        """Update round indicator."""
        pass

    def show_synthesis(self, show: bool = True):
        """Show/hide synthesis panel."""
        self.query_one("#synthesis-panel").display = show