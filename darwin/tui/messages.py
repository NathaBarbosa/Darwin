"""
Darwin TUI - Shared Messages
Common message types to avoid circular imports.
"""

from __future__ import annotations

from textual.message import Message
from typing import Any, Dict


class PlanSubmitted(Message):
    """Message when a plan is submitted for approval."""
    def __init__(self, plan: Dict[str, Any]):
        super().__init__(None)
        self.plan = plan


class ChatScreenMessageSubmitted(Message):
    """Message when a chat message is submitted."""
    def __init__(self, message: str):
        super().__init__(None)
        self.message = message


class ProjectScreenPlanSubmitted(Message):
    """Message when a project plan is submitted."""
    def __init__(self, plan: Dict[str, Any]):
        super().__init__(None)
        self.plan = plan


class CatPetted(Message):
    """Message when cat is petted."""
    def __init__(self, sender):
        super().__init__(sender)


class CatRightClicked(Message):
    """Message when cat is right-clicked."""
    def __init__(self, sender):
        super().__init__(sender)