"""
Darwin TUI - Cat Widget
The visible cat widget that displays the animated orange tabby.
"""

from __future__ import annotations

from textual.widget import Widget
from textual.reactive import reactive
from textual.containers import Container
from textual.widgets import Static
from textual.message import Message
from textual.events import Click, MouseDown

from .animator import CatAnimator, AnimationConfig
from .sprites import CatState, CAT_SPRITES_SMALL, CAT_SPRITES_LARGE


class CatWidget(Static):
    """
    The Orange Tabby Cat Widget.
    Displays the animated cat sprite and handles interactions.
    """

    # Reactive attributes for CSS styling
    cat_state = reactive(CatState.IDLE)
    cat_size = reactive("small")  # "small" or "large"

    DEFAULT_CSS = """
    CatWidget {
        width: auto;
        height: auto;
        min-width: 16;
        min-height: 8;
        content-align: center middle;
        padding: 0 1;
    }

    CatWidget.large {
        min-width: 32;
        min-height: 16;
    }

    CatWidget:hover {
        background: $surface-lighten-1;
    }

    /* State-based colors */
    CatWidget.-idle { color: #ff8c00; }
    CatWidget.-thinking { color: #ffaa00; }
    CatWidget.-typing { color: #ffcc00; }
    CatWidget.-happy { color: #ff9933; }
    CatWidget.-sad { color: #cc6600; }
    CatWidget.-sleeping { color: #cc7700; }
    CatWidget.-celebrating { color: #ff9933; }
    CatWidget.-curious { color: #ff8c00; }
    CatWidget.-wizard { color: #ffaa00; }
    CatWidget.-petting { color: #ff9933; }

    /* Size variants */
    CatWidget.small { 
        width: 16;
        height: 8;
    }

    CatWidget.large {
        width: 32;
        height: 16;
    }
    """

    def __init__(
        self,
        *args,
        animator: 'CatAnimator' = None,
        large: bool = False,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self._animator = None
        self._large = large
        self._animator_ref = None  # Will be set by parent

        # Set initial size class
        self.add_class("large" if large else "small")
        self.add_class("-idle")

    def compose(self):
        yield Static("", id="cat-sprite")

    def on_mount(self):
        """Initialize the cat sprite display."""
        self._update_sprite()

    def on_click(self, event: Click) -> None:
        """Handle click - pet the cat!"""
        self.post_message(CatPetted(self))

    def on_mouse_down(self, event: MouseDown) -> None:
        """Handle right-click for context menu."""
        if event.button == 3:  # Right click
            self.post_message(CatRightClicked(self))

    def set_animator(self, animator: 'CatAnimator'):
        """Set the animator reference."""
        self._animator_ref = animator

    def set_state(self, state: str):
        """Set cat state for CSS styling."""
        self.cat_state = state
        self.remove_class(*[f"-{s.value}" for s in __import__('darwin.tui.cat.sprites', fromlist=['CatState']).CatState])
        self.add_class(f"-{state}")

    def set_size(self, large: bool):
        """Change cat size."""
        self._large = large
        self.remove_class("small", "large")
        self.add_class("large" if large else "small")

    def _update_sprite(self):
        """Update the displayed sprite."""
        if hasattr(self, 'query_one'):
            try:
                sprite_widget = self.query_one("#cat-sprite", Static)
                # This will be updated by the animator
                pass
            except Exception:
                pass


class CatPetted(Message):
    """Message sent when cat is petted."""
    def __init__(self, sender: 'CatWidget'):
        super().__init__(sender)
        self.widget = sender


class CatRightClicked(Message):
    """Message sent when cat is right-clicked."""
    def __init__(self, sender: 'CatWidget'):
        super().__init__(sender)
        self.widget = sender