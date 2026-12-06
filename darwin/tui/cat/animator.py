"""
Darwin TUI - Cat Animator
Smooth frame animation with state transitions for the orange tabby cat.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Dict, Optional, Callable, Awaitable, List

from textual.widget import Widget
from textual.reactive import reactive

from .sprites import CatSprite, CatState, CAT_SPRITES_SMALL, CAT_SPRITES_LARGE


@dataclass
class AnimationConfig:
    sprite_set: Dict[CatState, CatSprite] = None  # type: ignore
    transition_frames: int = 3
    idle_timeout: float = 30.0
    use_large_sprites: bool = False


class CatAnimator:
    """
    Manages cat sprite animation with smooth state transitions.
    """

    def __init__(
        self,
        widget: Widget,
        config: Optional[AnimationConfig] = None,
        on_state_change: Optional[Callable[[CatState], Awaitable[None]]] = None,
    ):
        self.widget = widget
        self.config = config or AnimationConfig()
        self.on_state_change = on_state_change

        # Initialize sprite sets
        self.config.sprite_set = CAT_SPRITES_SMALL
        self._large_sprites = CAT_SPRITES_LARGE

        self._current_state = CatState.IDLE
        self._target_state = CatState.IDLE
        self._frame_index = 0.0
        self._transition_progress = 0.0
        self._idle_timer = 0.0
        self._running = False
        self._task: Optional[asyncio.Task] = None

        # Callbacks for external reactions
        self._reaction_callbacks: Dict[str, Callable] = {}

        # Track if we're in a transition
        self._in_transition = False

    @property
    def current_state(self) -> CatState:
        return self._current_state

    @property
    def current_sprite(self) -> CatSprite:
        sprite_set = self._large_sprites if self.config.use_large_sprites else self.config.sprite_set
        return sprite_set.get(self._current_state, sprite_set[CatState.IDLE])

    @property
    def current_frame(self) -> List[str]:
        sprite = self.current_sprite
        if not sprite.frames:
            return ["  /\\_/\\  ", " ( o.o ) ", " =  ^ = ", "  ^^ ^^  ", "  |  |  "]
        return sprite.frames[int(self._frame_index) % len(sprite.frames)]

    async def start(self):
        """Start animation loop."""
        self._running = True
        self._task = asyncio.create_task(self._animation_loop())

    async def stop(self):
        """Stop animation loop."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def set_state(self, state: CatState, immediate: bool = False):
        """Transition to new state."""
        if state == self._current_state and not immediate:
            return

        self._target_state = state

        if immediate:
            self._current_state = state
            self._frame_index = 0.0
            self._refresh_widget()
            if self.on_state_change:
                await self.on_state_change(state)
        else:
            self._in_transition = True
            # Smooth transition will happen in animation loop

    async def set_sprite_size(self, large: bool):
        """Switch between small/large sprites."""
        self.config.use_large_sprites = large
        self._frame_index = 0.0
        self._refresh_widget()

    async def react(self, trigger: str, duration: float = 2.0):
        """React to a trigger (e.g., 'task_complete', 'error')."""
        from .sprites import CatState

        # Map triggers to states
        reaction_map = {
            "task_start": CatState.CURIOUS,
            "task_complete": CatState.HAPPY,
            "validation_pass": CatState.HAPPY,
            "validation_fail": CatState.SAD,
            "error": CatState.SAD,
            "budget_warning": CatState.CURIOUS,
            "budget_exceeded": CatState.SAD,
            "debate_start": CatState.WIZARD,
            "debate_end": CatState.CELEBRATING,
            "user_input": CatState.CURIOUS,
            "pet": CatState.PETTING,
        }

        if trigger in reaction_map:
            await self.set_state(reaction_map[trigger])
            # Auto-return to idle after duration
            asyncio.create_task(self._auto_return(duration))

    async def _auto_return(self, delay: float):
        await asyncio.sleep(delay)
        if self._current_state != CatState.IDLE:
            await self.set_state(CatState.IDLE)

    async def pet(self):
        """Special pet reaction - purr animation."""
        await self.set_state(CatState.PETTING, immediate=True)
        await asyncio.sleep(1.5)
        await self.set_state(CatState.HAPPY)
        await asyncio.sleep(1.0)
        await self.set_state(CatState.IDLE)

    async def _auto_return(self, delay: float):
        await asyncio.sleep(delay)
        if self._current_state != CatState.IDLE:
            await self.set_state(CatState.IDLE)

    async def _animation_loop(self):
        """Main animation loop - runs at ~60 FPS."""
        last_time = asyncio.get_event_loop().time()

        while self._running:
            now = asyncio.get_event_loop().time()
            dt = now - last_time
            last_time = now

            # Update idle timer
            if self._current_state == CatState.IDLE:
                self._idle_timer += dt
                if self._idle_timer >= self.config.idle_timeout:
                    await self.set_state(CatState.SLEEPING)
            else:
                self._idle_timer = 0.0

            # Handle transitions
            if self._current_state != self._target_state:
                self._transition_progress += dt * 8  # Transition speed
                if self._transition_progress >= 1.0:
                    self._current_state = self._target_state
                    self._transition_progress = 0.0
                    self._frame_index = 0.0
                    self._in_transition = False
            else:
                self._in_transition = False
                # Advance frame
                sprite = self.current_sprite
                frame_duration = sprite.frame_delay
                self._frame_index += dt / frame_duration

            # Refresh widget
            self._refresh_widget()

            # Sleep for next frame (~60 FPS)
            await asyncio.sleep(1/60)

    def _refresh_widget(self):
        """Update widget content from main thread."""
        if hasattr(self.widget, 'app') and self.widget.app:
            frame = self.current_frame
            content = "\n".join(frame)
            # Use call_from_thread to safely update from async task
            try:
                self.widget.app.call_from_thread(self._update_widget_content, content)
            except Exception:
                pass  # Widget might be disposed

    def _update_widget_content(self, content: str):
        """Actually update the widget (called from main thread)."""
        try:
            self.widget.update(content)
        except Exception:
            pass  # Widget might be disposed

    def get_current_frame_text(self) -> str:
        """Get current frame as text (for testing/debugging)."""
        return "\n".join(self.current_frame)

    def get_current_state_name(self) -> str:
        """Get current state name for display."""
        return self._current_state.value