"""
Darwin TUI - Plan View Widget
Displays the execution plan with subtasks and dependencies.
"""

from __future__ import annotations

from textual.widget import Widget
from textual.widgets import Tree, Static, Label
from textual.containers import Container, Vertical
from textual.widgets import Button, Checkbox
from textual.reactive import reactive
from textual.message import Message

from ..screens.project import PlanSubmitted


class PlanView(Widget):
    """
    Plan view widget showing subtasks with dependencies and status.
    """

    DEFAULT_CSS = """
    PlanView {
        height: 1fr;
        border: solid $primary;
        background: $surface;
        padding: 1;
    }

    PlanView .subtask-pending { color: $warning; }
    PlanView .subtask-running { color: $primary; }
    PlanView .subtask-complete { color: $success; }
    PlanView .subtask-failed { color: $error; }
    PlanView .subtask-skipped { color: $text-muted; }
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._plan = None
        self._tree = None

    def compose(self):
        yield Static("No plan loaded. Create a project to see the plan here.", id="plan-placeholder")

    def set_plan(self, plan: dict):
        """Set the execution plan."""
        self._plan = plan
        self._build_tree()

    def _build_tree(self):
        """Build the plan tree."""
        if not self._plan:
            return

        # Remove placeholder
        try:
            self.query_one("#plan-placeholder").remove()
        except Exception:
            pass

        # Create tree
        tree = Tree("📋 Execution Plan")
        tree.root.expand()

        subtasks = self._plan.get("subtasks", [])
        for i, subtask in enumerate(subtasks):
            # Determine status icon
            status = subtask.get("status", "pending")
            icons = {
                "pending": "⏳",
                "running": "🔄",
                "complete": "✅",
                "failed": "❌",
                "skipped": "⏭️",
            }
            icon = icons.get(status, "⏳")

            # Format subtask
            label = f"{icon} #{i+1} {subtask.get('description', 'Unknown')[:60]}"
            if subtask.get("depends_on"):
                deps = ", ".join(str(d+1) for d in subtask.get("depends_on", []))
                label += f" [dim](depends on: {deps})[/dim]"

            node = tree.root.add(label)
            node.data = {"index": i, "subtask": subtask}

        # Mount tree
        self.mount(tree, after="#plan-placeholder")

    def clear(self):
        """Clear the plan view."""
        try:
            self.query_one("Tree").remove()
        except Exception:
            pass
        self.mount(Static("No plan loaded.", id="plan-placeholder"))