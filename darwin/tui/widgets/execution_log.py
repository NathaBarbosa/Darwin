"""
Darwin TUI - Execution Log Widget
Shows real-time execution progress with subtask status.
"""

from __future__ import annotations

from textual.widget import Widget
from textual.widgets import RichLog, Static, ProgressBar, Label
from textual.containers import Container, Vertical
from textual.reactive import reactive
from textual.widgets import DataTable

from ..screens.project import PlanSubmitted


class ExecutionLog(RichLog):
    """
    Execution log showing real-time subtask execution progress.
    """

    DEFAULT_CSS = """
    ExecutionLog {
        height: 1fr;
        border: solid $primary;
        background: $surface;
        padding: 1;
    }

    ExecutionLog .subtask-start { color: $primary; }
    ExecutionLog .subtask-complete { color: $success; }
    ExecutionLog .subtask-failed { color: $error; }
    ExecutionLog .subtask-retry { color: $warning; }
    ExecutionLog .validation-pass { color: $success; }
    ExecutionLog .validation-fail { color: $error; }
    ExecutionLog .handoff { color: $warning; }
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._subtask_status = {}

    def log_subtask_start(self, index: int, description: str, agent: str):
        """Log subtask start."""
        self.write(f"[bold blue]▶[/bold blue] Subtask #{index+1}: {description[:60]} [dim](agent: {agent})[/dim]", classes="subtask-start")

    def log_subtask_complete(self, index: int, description: str, cost: float = 0):
        """Log subtask completion."""
        self.write(f"[bold green]✓[/bold green] Subtask #{index+1}: {description[:60]} [dim](${cost:.4f})[/dim]", classes="subtask-complete")

    def log_subtask_failed(self, index: int, description: str, error: str):
        """Log subtask failure."""
        self.write(f"[bold red]✗[/bold red] Subtask #{index+1}: {description[:60]} [red]{error}[/red]", classes="subtask-failed")

    def log_subtask_retry(self, index: int, description: str, attempt: int):
        """Log subtask retry."""
        self.write(f"[bold yellow]↻[/bold yellow] Retry #{attempt} Subtask #{index+1}: {description[:60]}", classes="subtask-retry")

    def log_validation_pass(self, index: int, artifact_type: str):
        """Log validation pass."""
        self.write(f"[green]✓ Validated[/green] Subtask #{index+1} ({artifact_type})", classes="validation-pass")

    def log_validation_fail(self, index: int, artifact_type: str, issues: list):
        """Log validation failure."""
        issues_str = ", ".join(issues[:3])
        self.write(f"[red]✗ Validation Failed[/red] Subtask #{index+1} ({artifact_type}): {issues_str}", classes="validation-fail")

    def log_handoff(self, from_agent: str, to_agent: str, reason: str):
        """Log agent handoff."""
        self.write(f"[yellow]↻ Handoff[/yellow] {from_agent} → {to_agent}: {reason}", classes="handoff")

    def log_budget_update(self, spent: float, remaining: float):
        """Log budget update."""
        self.write(f"[dim]💰 Budget: ${spent:.4f} spent, ${remaining:.4f} remaining[/dim]")

    def clear_log(self):
        """Clear the log."""
        self.clear()