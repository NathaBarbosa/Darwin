"""
Darwin TUI - Cat Module
Orange Tabby Cat with animations and personality.
"""

from .sprites import CatSprite, CatState, CAT_SPRITES_SMALL, CAT_SPRITES_LARGE
from .animator import CatAnimator, AnimationConfig
from .widget import CatWidget
from ..messages import CatPetted, CatRightClicked

__all__ = [
    "CatSprite",
    "CatState",
    "CAT_SPRITES_SMALL",
    "CAT_SPRITES_LARGE",
    "CatAnimator",
    "AnimationConfig",
    "CatWidget",
    "CatPetted",
    "CatRightClicked",
]