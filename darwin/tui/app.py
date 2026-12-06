"""
Darwin TUI - Main Application
Orange Tabby Cat Edition
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Optional, Dict, Any

from textual.app import App, ComposeResult
from textual.widgets import Header, Footer, Static, Button, Label
from textual.containers import Container, Vertical, Horizontal
from textual.widgets import TabbedContent, TabPane
from textual.reactive import reactive
from textual.css.query import NoMatches

from .cat import CatWidget, CatAnimator, AnimationConfig, CatState
from .screens import (
    ChatScreen, ProjectScreen, DebateScreen, 
    BudgetScreen, AgentsScreen, SettingsScreen, HelpScreen
)
from .widgets import StatusBar
from .keybindings import KeyBindingManager, KeyContext
from .messages import PlanSubmitted


class DarwinTUI(App):
    """Darwin TUI - Orange Cat Edition"""
    
    TITLE = "Darwin AI Orchestrator"
    SUB_TITLE = "🐱 Orange Cat Edition"
    
    def __init__(self, darwin_orchestrator=None, config_path: str = "config/agents.yaml", initial_task: str = "", **kwargs):
        super().__init__(**kwargs)
        self.darwin = darwin_orchestrator
        self.config_path = config_path
        self.initial_task = initial_task
        self.cat_animator: Optional[CatAnimator] = None
        self.keybindings = KeyBindingManager()
        self._current_screen = "chat"
        self._cat_visible = True
        self._cat_large = False
    
    CSS = """
    Screen {
        background: $surface;
    }
    
    #main {
        layout: horizontal;
        height: 1fr;
    }
    
    #cat-panel {
        width: 16;
        height: 100%;
        background: $surface-darken-1;
        border-right: solid $primary;
        padding: 1;
        content-align: center middle;
    }
    
    #cat-panel.large {
        width: 36;
    }
    
    #cat-widget {
        width: 100%;
        height: 1fr;
        content-align: center middle;
    }
    
    #screen-stack {
        width: 1fr;
        height: 1fr;
        layout: vertical;
    }
    
    .screen-header {
        height: 3;
        background: $primary;
        color: $text;
        content-align: center middle;
        text-style: bold;
        text-align: center;
    }
    
    #screen-stack {
        width: 1fr;
        height: 1fr;
        layout: vertical;
    }
    
    .screen-header {
        height: 3;
        background: $primary;
        color: $text;
        content-align: center middle;
        text-style: bold;
        text-align: center;
    }
    
    .screen-container {
        height: 1fr;
        padding: 1;
    }
    
    .panel {
        border: solid $primary;
        background: $surface;
        padding: 1;
        margin: 1;
    }
    
    .action-bar {
        height: 3;
        background: $surface-darken-1;
        border-top: solid $primary;
        padding: 0 1;
    }
    
    .screen-header {
        height: 3;
        background: $primary;
        color: $text;
        content-align: center middle;
        text-style: bold;
        text-align: center;
    }
    
    .screen-container {
        height: 1fr;
        padding: 1;
    }
    
    .panel {
        border: solid $primary;
        background: $surface;
        padding: 1;
        margin: 1;
    }
    
    .action-bar {
        height: 3;
        background: $surface-darken-1;
        border-top: solid $primary;
        padding: 0 1;
    }
    
    .screen-header {
        height: 3;
        background: $primary;
        color: $text;
        content-align: center middle;
        text-style: bold;
        text-align: center;
    }
    
    .screen-container {
        height: 1fr;
        padding: 1;
    }
    
    .panel {
        border: solid $primary;
        background: $surface;
        padding: 1;
        margin: 1;
    }
    
    .action-bar {
        height: 3;
        background: $surface-darken-1;
        border-top: solid $primary;
        padding: 0 1;
    }
    
    .screen-header {
        height: 3;
        background: $primary;
        color: $text;
        content-align: center middle;
        text-style: bold;
        text-align: center;
    }
    
    .screen-container {
        height: 1fr;
        padding: 1;
    }
    
    .panel {
        border: solid $primary;
        background: $surface;
        padding: 1;
        margin: 1;
    }
    
    .action-bar {
        height: 3;
        background: $surface-darken-1;
        border-top: solid $primary;
        padding: 0 1;
    }
    
    .screen-header {
        height: 3;
        background: $primary;
        color: $text;
        content-align: center middle;
        text-style: bold;
        text-align: center;
    }
    
    .screen-container {
        height: 1fr;
        padding: 1;
    }
    
    .panel {
        border: solid $primary;
        background: $surface;
        padding: 1;
        margin: 1;
    }
    
    .action-bar {
        height: 3;
        background: $surface-darken-1;
        border-top: solid $primary;
        padding: 0 1;
    }
    
    .screen-header {
        height: 3;
        background: $primary;
        color: $text;
        content-align: center middle;
        text-style: bold;
        text-align: center.
    }
    
    .screen-container {
        height: 1fr;
        padding: 1;
    }
    
    .panel {
        border: solid $primary;
        background: $surface;
        padding: 1;
        margin: 1;
    }
    
    .action-bar {
        height: 3;
        background: $surface-darken-1;
        border-top: solid $primary;
        padding: 0 1;
    }
    
    .screen-header {
        height: 3;
        background: $primary;
        color: $text;
        content-align: center middle;
        text-style: bold;
        text-align: center.
    }
    
    .screen-container {
        height: 1fr;
        padding: 1.
    }
    
    .panel {
        border: solid $primary;
        background: $surface;
        padding: 1;
        margin: 1.
    }
    
    .action-bar {
        height: 3.
        background: $surface-darken-1.
        border-top: solid $primary.
        padding: 0 1.
    }
    
    .screen-header {
        height: 3.
        background: $primary.
        color: $text.
        content-align: center middle;
        text-style: bold;
        text-align: center.
    }
    
    .screen-container {
        height: 1fr.
        padding: 1.
    }
    
    .panel {
        border: solid $primary.
        background: $surface.
        padding: 1.
        margin: 1.
    }
    
    .action-bar {
        height: 3.
        background: $surface-darken-1.
        border-top: solid $primary.
        padding: 0 1.
    }
    
    .screen-header {
        height: 3.
        background: $primary.
        color: $text.
        content-align: center middle.
        text-style: bold.
        text-align: center.
    }
    
    .screen-container {
        height: 1fr.
        padding: 1.
    }
    
    .panel {
        border: solid $primary.
        background: $surface.
        padding: 1.
        margin: 1.
    }
    
    .action-bar {
        height: 3.
        background: $surface-darken-1.
        border-top: solid $primary.
        padding: 0 1.
    }
    """
    
    BINDINGS = [
        ("ctrl+q", "quit", "Quit"),
        ("ctrl+1", "switch_screen('chat')", "Chat"),
        ("ctrl+2", "switch_screen('project')", "Project"),
        ("ctrl+3", "switch_screen('debate')", "Debate"),
        ("ctrl+4", "switch_screen('budget')", "Budget"),
        ("ctrl+5", "switch_screen('agents')", "Agents"),
        ("ctrl+s", "switch_screen('settings')", "Settings"),
        ("f1", "help", "Help"),
        ("ctrl+r", "reload", "Reload"),
        ("ctrl+l", "clear_log", "Clear"),
        ("ctrl+c", "toggle_cat_panel", "Cat Panel"),
        ("ctrl+shift+c", "toggle_cat_size", "Cat Size"),
    ]

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        
        with Horizontal(id="main"):
            # Cat panel (always visible on left)
            with Vertical(id="cat-panel"):
                yield Static(
                    "  /\\_/\\  \n ( o.o ) \n =  ^ =  \n  ^^ ^^  \n  |  |  ",
                    id="cat-widget",
                    classes="cat-widget",
                )
            
            # Main screen stack
            with Vertical(id="screen-stack"):
                yield ChatScreen(id="chat-screen", darwin=self.darwin, task=self.initial_task, classes="screen-container")
                yield ProjectScreen(id="project-screen", darwin=self.darwin, classes="screen-container")
                yield DebateScreen(id="debate-screen", darwin=self.darwin, classes="screen-container")
                yield BudgetScreen(id="budget-screen", darwin=self.darwin, classes="screen-container")
                yield AgentsScreen(id="agents-screen", darwin=self.darwin, classes="screen-container")
                yield SettingsScreen(id="settings-screen", darwin=self.darwin, classes="screen-container")
                yield HelpScreen(id="help-screen", darwin=self.darwin, classes="screen-container")
        
        yield StatusBar(id="status-bar")
        yield Footer()

    async def on_mount(self):
        # Initialize cat animator
        cat_widget = self.query_one("#cat-widget", Static)
        self.cat_animator = CatAnimator(
            widget=cat_widget,
            config=AnimationConfig(
                sprite_set=None,  # Will use default
                idle_timeout=30.0,
            ),
            on_state_change=self._on_cat_state_change,
        )
        await self.cat_animator.start()
        
        # Show initial screen
        await self.switch_screen("chat")
        
        # Start budget monitoring
        asyncio.create_task(self._budget_monitor())
        
        # Set initial keybinding context
        self.keybindings.set_context(KeyContext.GLOBAL)

    async def on_unmount(self):
        if self.cat_animator:
            await self.cat_animator.stop()

    async def _on_cat_state_change(self, state: CatState):
        """React to cat state changes."""
        # Update status bar cat mood indicator
        try:
            status_bar = self.query_one("#status-bar", StatusBar)
            status_bar.cat_mood = state.value
        except Exception:
            pass

    async def switch_screen(self, screen_name: str):
        """Switch active screen with animation."""
        screens = {
            "chat": "#chat-screen",
            "project": "#project-screen", 
            "debate": "#debate-screen",
            "budget": "#budget-screen",
            "agents": "#agents-screen",
            "settings": "#settings-screen",
            "help": "#help-screen",
        }
        
        # Update keybinding context
        context_map = {
            "chat": KeyContext.CHAT,
            "project": KeyContext.PROJECT,
            "debate": KeyContext.DEBATE,
            "budget": KeyContext.BUDGET,
            "agents": KeyContext.AGENTS,
            "settings": KeyContext.SETTINGS,
            "help": KeyContext.HELP,
        }
        if screen_name in context_map:
            self.keybindings.set_context(context_map[screen_name])
        
        for name, selector in screens.items():
            try:
                screen = self.query_one(selector)
                screen.display = (name == screen_name)
                if name == screen_name:
                    screen.add_class("visible")
                    screen.focus()
                else:
                    screen.remove_class("visible")
            except Exception:
                pass
        
        self._current_screen = screen_name
        
        # Update footer
        self._update_footer()

    def _update_footer(self):
        """Update footer with current screen info."""
        pass

    async def action_switch_screen(self, screen_name: str):
        await self.switch_screen(screen_name)

    async def action_toggle_cat_panel(self):
        """Toggle cat panel visibility."""
        self._cat_visible = not self._cat_visible
        try:
            cat_panel = self.query_one("#cat-panel", Container)
            cat_panel.display = self._cat_visible
        except Exception:
            pass

    async def action_toggle_cat_size(self):
        """Toggle cat sprite size."""
        if self.cat_animator:
            self._cat_large = not self._cat_large
            await self.cat_animator.set_sprite_size(self._cat_large)
            try:
                cat_panel = self.query_one("#cat-panel", Container)
                cat_panel.add_class("large") if self._cat_large else cat_panel.remove_class("large")
            except Exception:
                pass

    async def action_reload(self):
        """Reload configuration."""
        if self.darwin:
            self.darwin.registry.reload()
            self.notify("Configuration reloaded!", title="Reload", severity="information")

    async def action_clear_log(self):
        """Clear current screen log."""
        current = self._current_screen
        if current == "chat":
            try:
                chat_screen = self.query_one("#chat-screen", ChatScreen)
                chat_screen.query_one("#chat-log", ChatLog).clear()
            except Exception:
                pass

    async def action_help(self):
        """Show help screen."""
        await self.switch_screen("help")

    async def _budget_monitor(self):
        """Monitor budget and react."""
        while True:
            await asyncio.sleep(5)
            if self.darwin and self.cat_animator:
                try:
                    budget = self.darwin.budget.summary()
                    percent = budget.get("percent_used", 0)
                    
                    if percent >= 95:
                        await self.cat_animator.react("budget_exceeded")
                    elif percent >= 80:
                        await self.cat_animator.react("budget_warning")
                    
                    # Update status bar
                    status_bar = self.query_one("#status-bar", StatusBar)
                    status_bar.update_budget(budget)
                except Exception:
                    pass

    async def on_cat_petted(self, event: CatPetted):
        """Handle cat pet event."""
        if self.cat_animator:
            await self.cat_animator.pet()

    async def on_cat_right_clicked(self, event: CatRightClicked):
        """Handle cat right-click for context menu."""
        # Could show a context menu here
        pass

    # Message handlers for screens
    async def on_chat_screen_message_submitted(self, message):
        """Handle chat message submission."""
        pass

    async def on_project_screen_plan_submitted(self, event: PlanSubmitted):
        """Handle project plan submission."""
        project_screen = self.query_one("#project-screen", ProjectScreen)
        project_screen.set_plan(event.plan)


# Standalone cat demo
def cat_demo():
    """Run just the cat animation demo."""
    from textual.app import App
    from textual.widgets import Static
    from darwin.tui.cat import CatAnimator, AnimationConfig, CatWidget, CatState
    from darwin.tui.cat.sprites import CAT_SPRITES_SMALL, CAT_SPRITES_LARGE

    class CatDemoApp(App):
        def compose(self):
            yield Static("🐱 Darwin's Orange Tabby Cat Demo", classes="title")
            yield Static(id="cat-widget", classes="cat-widget")
            yield Static("Press Ctrl+C to quit, click cat to pet!", classes="hint")

        def on_mount(self):
            self.cat_widget = self.query_one("#cat-widget", Static)
            self._animator = CatAnimator(
                widget=self.cat_widget,
                config=AnimationConfig(
                    sprite_set=CAT_SPRITES_LARGE,
                    idle_timeout=10.0,
                ),
            )
            self._animator.start()

        def on_click(self, event):
            if hasattr(self, '_animator'):
                self._animator.pet()

    app = CatDemoApp()
    app.run()


def main():
    """Main entry point for Darwin TUI."""
    import sys
    import os
    from pathlib import Path
    
    # Load environment variables
    env_path = Path(__file__).parent.parent.parent / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                os.environ.setdefault(k.strip(), v.strip())
    
    # Parse arguments
    import argparse
    parser = argparse.ArgumentParser(
        prog="darwin-tui",
        description="Darwin AI Orchestrator - Terminal UI with Orange Tabby Cat",
    )
    
    parser.add_argument(
        "mode",
        nargs="?",
        choices=["chat", "project", "debate", "budget", "agents", "settings", "help", "cat"],
        default="chat",
        help="Mode to start in (default: chat)"
    )
    
    parser.add_argument(
        "-c", "--config",
        default="config/agents.yaml",
        help="Path to agents.yaml config file"
    )
    
    parser.add_argument(
        "--theme",
        default="default",
        choices=[
            "default", "dracula", "nord", 
            "catppuccin-mocha", "catppuccin-latte",
            "solarized-dark", "high-contrast"
        ],
        help="Color theme"
    )
    
    parser.add_argument(
        "--cat-size",
        choices=["small", "large"],
        default="small",
        help="Cat sprite size"
    )
    
    parser.add_argument(
        "--no-cat",
        action="store_true",
        help="Disable cat animation"
    )
    
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Verbose logging"
    )
    
    args = parser.parse_args()
    
    # Setup logging
    import logging
    level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )
    
    # Load environment variables
    env_path = Path(__file__).parent.parent.parent / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                os.environ.setdefault(k.strip(), v.strip())
    
    # Set environment for theme
    os.environ["DARWIN_TUI_THEME"] = args.theme
    os.environ["DARWIN_CAT_SIZE"] = args.cat_size
    os.environ["DARWIN_NO_CAT"] = "1" if args.no_cat else "0"
    
    # Run TUI
    try:
        if args.mode == "cat":
            cat_demo()
        else:
            from darwin.orchestrator.graph import build_darwin
            
            darwin = build_darwin(args.config)
            app = DarwinTUI(darwin_orchestrator=darwin, initial_task=args.task)
            app.run()
            
    except KeyboardInterrupt:
        print("\nGoodbye! 🐱")
        sys.exit(0)
    except Exception as e:
        print(f"Error: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "cat":
        cat_demo()
    else:
        print("Darwin TUI - Orange Cat Edition")
        print("Usage: darwin-tui [cat]")
        print("  cat  - Run cat animation demo")