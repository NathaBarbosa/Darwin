"""
Darwin TUI - Status Bar Widget
Shows budget, model, cat mood, and system status.
"""

from __future__ import annotations

from textual.widget import Widget
from textual.widgets import Static, ProgressBar
from textual.containers import Horizontal, Vertical
from textual.reactive import reactive
from textual.widgets import Sparkline

from ..cat import CatState


class StatusBar(Static):
    """
    Status bar showing budget, model, cat mood, and system status.
    """

    DEFAULT_CSS = """
    StatusBar {
        height: 3;
        dock: bottom;
        background: $surface-darken-1;
        border: solid $primary;
        padding: 0 1;
    }

    StatusBar .left-section {
        width: 40%;
    }

    StatusBar .center-section {
        width: 30%;
        content-align: center middle;
    }

    StatusBar .right-section {
        width: 30%;
        content-align: right middle;
    }

    StatusBar .cat-mood {
        text-style: bold;
    }

    StatusBar .budget-ok { color: $success; }
    StatusBar .budget-warning { color: $warning; }
    StatusBar .budget-critical { color: $error; }
    """

    # Reactives for auto-updating
    budget_percent = reactive(0.0)
    current_model = reactive("auto")
    cat_mood = reactive("idle")
    tokens_per_second = reactive(0.0)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._budget_data = {}

    def compose(self):
        yield Horizontal(
            # Left: Cat mood + model
            Static("", id="left-section", classes="left-section"),
            # Center: Budget bar
            Vertical(
                Static("", id="budget-text"),
                ProgressBar(id="budget-bar", show_eta=False),
                classes="center-section",
            ),
            # Right: Tokens/sec + time
            Static("", id="right-section", classes="right-section"),
        )

    def on_mount(self):
        self._update_display()

    def watch_budget_percent(self, value: float):
        self._update_budget_bar()

    def watch_current_model(self, value: str):
        self._update_display()

    def watch_cat_mood(self, value: str):
        self._update_display()

    def watch_tokens_per_second(self, value: float):
        self._update_display()

    def update_budget(self, budget_data: dict):
        """Update budget data."""
        self._budget_data = budget_data
        self.budget_percent = budget_data.get("percent_used", 0)

    def update_model(self, model: str):
        self.current_model = model

    def update_cat_mood(self, mood: str):
        self.cat_mood = mood

    def update_tps(self, tps: float):
        self.tokens_per_second = tps

    def _update_display(self):
        """Update all display elements."""
        self._update_left_section()
        self._update_budget_bar()
        self._update_right_section()

    def _update_left_section(self):
        """Update left section (cat + model)."""
        left = self.query_one("#left-section", Static)
        mood_emoji = self._get_mood_emoji(self.cat_mood)
        left.update(f"{self.cat_mood.title()} {self._get_mood_emoji(self.cat_mood)}  │  🤖 {self.current_model}")

    def _update_budget_bar(self):
        """Update budget progress bar."""
        bar = self.query_one("#budget-bar", ProgressBar)
        text = self.query_one("#budget-text", Static)
        
        bar.progress = self.budget_percent
        bar.total = 100
        
        # Color based on percentage
        if self.budget_percent >= 95:
            bar.style = "red"
            status = "🔴 CRITICAL"
        elif self.budget_percent >= 80:
            bar.style = "yellow"
            status = "🟡 WARNING"
        else:
            bar.style = "green"
            status = "🟢 OK"
        
        text.update(f"Budget: {self.budget_percent:.1f}% {status}")

    def _update_right_section(self):
        """Update right section (TPS + time)."""
        right = self.query_one("#right-section", Static)
        right.update(f"⚡ {self.tokens_per_second:.1f} tok/s  │  🕐 {__import__('datetime').datetime.now().strftime('%H:%M:%S')}")

    def _get_mood_emoji(self, mood: str) -> str:
        """Get emoji for cat mood."""
        emojis = {
            "idle": "😺",
            "thinking": "🤔",
            "typing": "⌨️",
            "happy": "😸",
            "sad": "😿",
            "sleeping": "😴",
            "celebrating": "🎉",
            "curious": "😺",
            "wizard": "🧙",
            "petting": "💗",
        }
        return emojis.get(mood, "🐱")