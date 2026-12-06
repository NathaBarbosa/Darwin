"""
Darwin TUI - Agents Screen
Agent management and configuration.
"""

from __future__ import annotations

from textual.screen import Screen
from textual.widgets import Static, DataTable, Button, Input, Select, Checkbox
from textual.containers import Container, Vertical, Horizontal
from textual.widgets import Label
from textual.reactive import reactive

from ..widgets import StatusBar


class AgentsScreen(Screen):
    """Agent management screen."""

    BINDINGS = [
        ("r", "reload", "Reload"),
        ("a", "add_agent", "Add Agent"),
        ("e", "edit_agent", "Edit"),
        ("d", "disable_agent", "Disable"),
        ("escape", "back", "Back"),
    ]

    def __init__(self, darwin=None, **kwargs):
        super().__init__(**kwargs)
        self.darwin = darwin

    def compose(self):
        yield Container(
            Static("🤖 Agent Management", classes="screen-header"),
            # Agent table
            Static("📋 Available Agents", classes="panel-title"),
            DataTable(id="agents-table"),
            # Controls
            Horizontal(
                Button("🔄 Reload (r)", id="btn-reload", variant="primary"),
                Button("➕ Add Agent (a)", id="btn-add", variant="success"),
                Button("✏️ Edit (e)", id="btn-edit", variant="primary"),
                Button("🗑️ Disable (d)", id="btn-disable", variant="error"),
                id="agents-actions",
                classes="action-bar",
            ),
            Static("", id="agents-status", classes="project-status"),
            id="agents-container",
        )

    async def on_mount(self):
        self.table = self.query_one("#agents-table", DataTable)
        self.table.add_columns("Agent ID", "Provider", "Model", "Tier", "Capabilities", "Priority", "Cost/1k", "Status")
        self.table.zebra_stripes = True
        self.refresh_agents()

    def refresh_agents(self):
        """Refresh agent list from registry."""
        if not self.darwin:
            return

        table = self.query_one("#agents-table", DataTable)
        table.clear()

        for agent in self.darwin.registry.all():
            caps = ", ".join(agent.capabilities[:3])
            if len(agent.capabilities) > 3:
                caps += f" +{len(agent.capabilities)-3} more"
            
            status = "✅ Enabled" if agent.agent_id in self.darwin.registry._agents else "❌ Disabled"
            
            table.add_row(
                agent.agent_id,
                agent.provider,
                agent.model,
                agent.tier,
                caps,
                str(agent.priority),
                f"${agent.cost_per_1k_input:.4f}/${agent.cost_per_1k_output:.4f}",
                status,
            )

    async def on_button_pressed(self, event):
        if event.button.id == "btn-reload":
            self.darwin.registry.reload()
            self.refresh_agents()
        elif event.button.id == "btn-add":
            self._show_add_agent_dialog()
        elif event.button.id == "btn-edit":
            self._edit_selected_agent()
        elif event.button.id == "btn-disable":
            self._disable_selected_agent()

    def _show_add_agent_dialog(self):
        """Show dialog to add new agent."""
        pass

    def _edit_selected_agent(self):
        """Edit selected agent."""
        pass

    def _disable_selected_agent(self):
        """Disable selected agent."""
        pass