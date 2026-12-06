"""
Darwin TUI - Budget Screen
Real-time budget tracking with charts.
"""

from __future__ import annotations

from textual.screen import Screen
from textual.widgets import Static, DataTable, Button, Label
from textual.containers import Container, Vertical, Horizontal
from textual.widgets import ProgressBar, Sparkline
from textual.reactive import reactive
from textual.widgets import Sparkline

from ..widgets import StatusBar


class BudgetScreen(Screen):
    """Budget tracking screen with real-time charts."""

    BINDINGS = [
        ("r", "refresh", "Refresh"),
        ("d", "details", "Details"),
        ("escape", "back", "Back"),
    ]

    def __init__(self, darwin=None, **kwargs):
        super().__init__(**kwargs)
        self.darwin = darwin

    def compose(self):
        yield Container(
            Static("💰 Budget & Cost Tracking", classes="screen-header"),
            Horizontal(
                # Budget overview
                Vertical(
                    Static("📊 Budget Overview", classes="panel-title"),
                    Static("", id="budget-overview", classes="budget-overview"),
                    id="budget-panel",
                    classes="panel",
                ),
                # Cost breakdown
                Vertical(
                    Static("📈 Cost Breakdown", classes="panel-title"),
                    Static("", id="cost-breakdown", classes="cost-breakdown"),
                    id="breakdown-panel",
                    classes="panel",
                ),
                id="budget-main",
            ),
            # Agent costs table
            Static("🤖 Agent Costs", classes="panel-title"),
            DataTable(id="agent-costs-table"),
            # Controls
            Horizontal(
                Button("🔄 Refresh (r)", id="btn-refresh", variant="primary"),
                Button("📊 Details (d)", id="btn-details", variant="primary"),
                Button("⚙️ Settings", id="btn-settings", variant="default"),
                id="budget-actions",
                classes="action-bar",
            ),
            Static("", id="budget-status", classes="project-status"),
            id="budget-container",
        )

    async def on_mount(self):
        self.table = self.query_one("#agent-costs-table", DataTable)
        self.table.add_columns("Agent", "Provider", "Tier", "Calls", "Tokens", "Cost ($)", "Avg Latency")
        self.table.zebra_stripes = True
        self.refresh_data()

    def refresh_data(self):
        """Refresh budget data."""
        if not self.darwin:
            return

        budget = self.darwin.budget.summary()
        metrics = self.darwin.metrics.get_summary() if hasattr(self.darwin, 'metrics') else {}

        # Update overview
        overview = self.query_one("#budget-overview", Static)
        overview.update(
            f"""[bold]Daily Limit:[/bold] ${budget.get('daily_limit_usd', 0):.2f}
[bold]Spent:[/bold] ${budget.get('spent_usd', 0):.4f}
[bold]Remaining:[/bold] ${budget.get('remaining_usd', 0):.4f}
[bold]Usage:[/bold] {budget.get('percent_used', 0):.1f}%
[bold]Total Calls:[/bold] {sum(m.get('total_calls', 0) for m in __import__('darwin').darwin.metrics.get_all_agent_metrics().values()) if hasattr(__import__('darwin').darwin, 'metrics') else 0}
[bold]Total Tokens:[/bold] {sum(m.get('total_input_tokens', 0) + m.get('total_output_tokens', 0) for m in __import__('darwin').darwin.metrics.get_all_agent_metrics().values()) if hasattr(__import__('darwin').darwin, 'metrics') else 0:,}"""
        )

        # Update table
        table = self.query_one("#agent-costs-table", DataTable)
        table.clear()
        
        if hasattr(self.darwin, 'metrics'):
            for agent_id, metrics in self.darwin.metrics.get_all_agent_metrics().items():
                total_tokens = metrics.get('total_input_tokens', 0) + metrics.get('total_output_tokens', 0)
                avg_latency = metrics.get('total_latency_ms', 0) / max(metrics.get('total_calls', 1), 1)
                table.add_row(
                    agent_id,
                    metrics.get('provider', 'unknown'),
                    metrics.get('tier', 'unknown'),
                    str(metrics.get('total_calls', 0)),
                    f"{total_tokens:,}",
                    f"{metrics.get('total_cost_usd', 0):.6f}",
                    f"{avg_latency:.1f}ms",
                )