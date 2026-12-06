"""
Darwin TUI - Project Screen
Full Project Manager workflow with plan approval and execution.
"""

from __future__ import annotations

from textual.screen import Screen
from textual.widgets import Static, RichLog, Button, Label, Tree
from textual.containers import Container, Vertical, Horizontal
from textual.widgets import DataTable, ProgressBar
from textual.reactive import reactive
from textual.widgets import Input
from textual.message import Message
from textual.widgets import Collapsible

from ..widgets import PlanView, ExecutionLog, StatusBar


class ProjectScreen(Screen):
    """Project Manager screen for complex multi-step tasks."""

    BINDINGS = [
        ("y", "approve_plan", "Approve"),
        ("n", "reject_plan", "Reject"),
        ("e", "edit_plan", "Edit"),
        ("space", "pause_resume", "Pause/Resume"),
        ("r", "retry_failed", "Retry"),
        ("k", "kill_task", "Kill"),
        ("d", "toggle_deps", "Deps"),
        ("escape", "cancel", "Cancel"),
    ]

    def __init__(self, darwin=None, **kwargs):
        super().__init__(**kwargs)
        self.darwin = darwin
        self._plan_approved = False
        self._execution_running = False
        self._paused = False

    def compose(self):
        yield Container(
            # Header
            Static("📋 Project Manager - Plan → Execute → Validate → Deliver", classes="screen-header"),
            # Main content area
            Horizontal(
                # Left: Plan view
                Vertical(
                    Static("📋 Execution Plan", classes="panel-title"),
                    PlanView(id="plan-view"),
                    id="plan-panel",
                    classes="panel",
                ),
                # Right: Execution log
                Vertical(
                    Static("⚡ Execution Log", classes="panel-title"),
                    ExecutionLog(id="execution-log"),
                    id="log-panel",
                    classes="panel",
                ),
                id="main-panels",
            ),
            # Action bar
            Horizontal(
                Button("✅ Approve (y)", id="btn-approve", variant="success", disabled=True),
                Button("❌ Reject (n)", id="btn-reject", variant="error", disabled=True),
                Button("✏️ Edit (e)", id="btn-edit", variant="primary", disabled=True),
                Button("⏸️ Pause (Space)", id="btn-pause", variant="warning", disabled=True),
                Button("🔄 Retry (r)", id="btn-retry", variant="primary", disabled=True),
                Button("🛑 Kill (k)", id="btn-kill", variant="error", disabled=True),
                Button("🔗 Deps (d)", id="btn-deps", variant="default", disabled=True),
                id="action-bar",
                classes="action-bar",
            ),
            # Progress bar
            ProgressBar(id="progress-bar", show_eta=False),
            # Status
            Static("", id="project-status", classes="project-status"),
            id="project-container",
        )

    async def on_mount(self):
        self.plan_view = self.query_one("#plan-view", PlanView)
        self.exec_log = self.query_one("#execution-log", ExecutionLog)
        self.progress = self.query_one("#progress-bar", ProgressBar)
        self.status = self.query_one("#project-status", Static)
        self.btn_approve = self.query_one("#btn-approve", Button)
        self.btn_reject = self.query_one("#btn-reject", Button)
        self.btn_edit = self.query_one("#btn-edit", Button)
        self.btn_pause = self.query_one("#btn-pause", Button)
        self.btn_retry = self.query_one("#btn-retry", Button)
        self.btn_kill = self.query_one("#btn-kill", Button)
        self.btn_deps = self.query_one("#btn-deps", Button)

        self.progress.visible = False
        self._update_status("Ready. Enter a task below or use `/projeto <task>` from chat.")

    def _update_status(self, message: str):
        self.status.update(message)

    def set_plan(self, plan: dict):
        """Set the execution plan."""
        self.plan_view.set_plan(plan)
        self.btn_approve.disabled = False
        self.btn_reject.disabled = False
        self.btn_edit.disabled = False
        self._update_status("Plan created. Review and approve to start execution.")

    async def on_button_pressed(self, event: Button.Pressed):
        """Handle button presses."""
        if event.button.id == "btn-approve":
            await self.action_approve_plan()
        elif event.button.id == "btn-reject":
            await self.action_reject_plan()
        elif event.button.id == "btn-edit":
            await self.action_edit_plan()
        elif event.button.id == "btn-pause":
            await self.action_pause_resume()
        elif event.button.id == "btn-retry":
            await self.action_retry_failed()
        elif event.button.id == "btn-kill":
            await self.action_kill_task()
        elif event.button.id == "btn-deps":
            await self.action_toggle_deps()

    async def action_approve_plan(self):
        """Approve the plan and start execution."""
        self._plan_approved = True
        self.btn_approve.disabled = True
        self.btn_reject.disabled = True
        self.btn_edit.disabled = True
        self.btn_pause.disabled = False
        self.btn_kill.disabled = False
        self.progress.visible = True
        self.progress.update(total=100, progress=0)

        # Start execution
        await self._start_execution()

    async def action_reject_plan(self):
        """Reject the plan."""
        self.query_one("#plan-view", PlanView).clear()
        self._update_status("Plan rejected. Enter a new task.")

    async def action_edit_plan(self):
        """Edit the plan."""
        # TODO: Implement plan editing
        pass

    async def action_pause_resume(self):
        """Pause or resume execution."""
        self._paused = not self._paused
        self.query_one("#btn-pause", Button).label = "▶️ Resume" if self._paused else "⏸️ Pause"

    async def action_retry_failed(self):
        """Retry failed subtasks."""
        pass

    async def action_kill_task(self):
        """Kill current execution."""
        pass

    async def action_toggle_deps(self):
        """Toggle dependency view."""
        pass

    async def _start_execution(self):
        """Start plan execution."""
        # This would integrate with Darwin's orchestrator
        pass


class PlanSubmitted(Message):
    """Message when a plan is submitted for approval."""
    def __init__(self, plan: dict):
        super().__init__(None)
        self.plan = plan