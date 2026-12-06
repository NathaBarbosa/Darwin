"""
Darwin TUI - Orange Tabby Cat Pixel Art Sprites
Based on the ASCII reference - Orange tabby with classic M pattern, stripes, amber eyes
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List
from enum import Enum


class CatState(Enum):
    IDLE = "idle"
    THINKING = "thinking"
    TYPING = "typing"
    HAPPY = "happy"
    SAD = "sad"
    SLEEPING = "sleeping"
    CELEBRATING = "celebrating"
    CURIOUS = "curious"
    WIZARD = "wizard"
    PETTING = "petting"


@dataclass
class CatSprite:
    frames: List[List[str]]  # List of frames, each frame is list of lines
    frame_delay: float = 0.15  # Seconds per frame
    loop: bool = True


# 16x8 Compact Sprites (for status bar)
CAT_SPRITES_SMALL: Dict[CatState, CatSprite] = {
    CatState.IDLE: CatSprite(frames=[
        ["  /\\_/\\  ", " ( o.o ) ", " =  ^ = ", "  ^^ ^^  ", "  |  |  "],
        ["  /\\_/\\  ", " ( o.o ) ", " =  ^ = ", "  ^^ ^^  ", "  |  |  "],
        ["  /\\_/\\  ", " ( o.o ) ", " =  ^ = ", "  vv vv  ", "  |  |  "],
        ["  /\\_/\\  ", " ( o.o ) ", " =  ^ = ", "  ^^ ^^  ", " ~ | | ~ "],
    ], frame_delay=0.8),

    CatState.THINKING: CatSprite(frames=[
        ["  /\\_/\\  ", " ( @.@ ) ", " =  - = ", "  ^^ ^^  ", "  |  |  "],
        ["  /\\_/\\  ", " ( @.@ ) ", " =  - = ", "  ^^ ^^  ", "  |  |  "],
        ["  /\\_/\\  ", " ( @.@ ) ", " =  ~ = ", "  ^^ ^^  ", "  |  |  "],
        ["  /\\_/\\  ", " ( @.@ ) ", " =  - = ", "  ^^ ^^  ", "  |  |  "],
    ], frame_delay=0.5),

    CatState.TYPING: CatSprite(frames=[
        ["  /\\_/\\  ", " ( o.o ) ", " >  . <  ", "  ^^ ^^  ", "  |  |  "],
        ["  /\\_/\\  ", " ( o.o ) ", " >  o <  ", "  ^^ ^^  ", "  |  |  "],
        ["  /\\_/\\  ", " ( o.o ) ", " >  . <  ", "  ^^ ^^  ", "  |  |  "],
        ["  /\\_/\\  ", " ( o.o ) ", " >  o <  ", "  ^^ ^^  ", "  |  |  "],
    ], frame_delay=0.15),

    CatState.HAPPY: CatSprite(frames=[
        ["  /\\_/\\  ", " ( ^.^ ) ", " >  ^ <  ", " ★  ★  ", "  ^ ^  "],
        ["  /\\_/\\  ", " ( ^.^ ) ", " >  ^ <  ", "  ★ ★  ", "  ^ ^  "],
        ["  /\\_/\\  ", " ( ^.^ ) ", " >  ^ <  ", "★  ★  ", "  ^ ^  "],
        ["  /\\_/\\  ", " ( ^.^ ) ", " >  ^ <  ", " ★  ★  ", "  ^ ^  "],
    ], frame_delay=0.3, loop=True),

    CatState.SAD: CatSprite(frames=[
        ["  /\\_/\\  ", " ( T.T ) ", " >  < <  ", "  vv vv  ", "  ~ ~  "],
        ["  /\\_/\\  ", " ( T.T ) ", " >  < <  ", "  vv vv  ", "  ~ ~  "],
        ["  /\\_/\\  ", " ( T.T ) ", " >  < <  ", "  vv vv  ", "  ~~~  "],
        ["  /\\_/\\  ", " ( T.T ) ", " >  < <  ", "  vv vv  ", "  ~ ~  "],
    ], frame_delay=0.6),

    CatState.SLEEPING: CatSprite(frames=[
        ["  /\\_/\\  ", " ( -.- ) ", " >  z <  ", "  zZ zZ  ", "  ()()  "],
        ["  /\\_/\\  ", " ( -.- ) ", " >  z <  ", "  zZ zZ  ", "  ()()  "],
        ["  /\\_/\\  ", " ( -.- ) ", " >  Z <  ", "  zZ zZ  ", "  ()()  "],
        ["  /\\_/\\  ", " ( -.- ) ", " >  z <  ", "  zZ zZ  ", "  ()()  "],
    ], frame_delay=1.5),

    CatState.CELEBRATING: CatSprite(frames=[
        ["  /\\_/\\  ", " ( ★.★ ) ", " >  ^ <  ", " ★ ✦ ★ ", " ^ ^ ^ "],
        ["  /\\_/\\  ", " ( ★.★ ) ", " >  ^ <  ", " ✦ ★ ✦ ", " ^ ^ ^ "],
        ["  /\\_/\\  ", " ( ★.★ ) ", " >  ^ <  ", " ★ ✦ ★ ", " ^ ^ ^ "],
    ], frame_delay=0.2),

    CatState.CURIOUS: CatSprite(frames=[
        ["  /\\_/\\  ", " ( @.@ ) ", " >  o <  ", " ^^ ^^  ", "  |  |  "],
        ["  /\\_/\\  ", " ( @.@ ) ", " >  o <  ", " ^^ ^^  ", "  |  |  "],
        ["  /\\_/\\  ", " ( @.@ ) ", " >  ~ <  ", " ^^ ^^  ", "  |  |  "],
    ], frame_delay=0.4),

    CatState.WIZARD: CatSprite(frames=[
        ["  /\\_/\\  ", " ( ◉.◉ ) ", " >  * <  ", " ✨ ✨  ", " ✨ ✨ "],
        ["  /\\_/\\  ", " ( ◉.◉ ) ", " >  * <  ", "  ✨  ", "  ✨  "],
        ["  /\\_/\\  ", " ( ◉.◉ ) ", " >  * <  ", " ✨ ✨  ", " ✨ ✨ "],
    ], frame_delay=0.3),

    CatState.PETTING: CatSprite(frames=[
        ["  /\\_/\\  ", " ( ^.^ ) ", " >  ^ <  ", " 💗 💗 ", " 💗 💗 "],
        ["  /\\_/\\  ", " ( ^.^ ) ", " >  ^ <  ", "  💗  ", "  💗  "],
        ["  /\\_/\\  ", " ( ^.^ ) ", " >  ^ <  ", " 💗 💗 ", " 💗 💗 "],
    ], frame_delay=0.2, loop=False),
}

# 32x16 Detailed Sprites with Tabby Stripes
CAT_SPRITES_LARGE: Dict[CatState, CatSprite] = {
    CatState.IDLE: CatSprite(frames=[
        [
            "        /\\_/\\        ",
            "       ( o.o )       ",
            "        = ^ =        ",
            "       /  ^ \\       ",
            "      |  ^ ^ |      ",
            "      |  | | |      ",
            "      |  | | |      ",
            "      `---' `---'    ",
            "         | |         ",
            "        ~ | | ~      ",
        ],
        [
            "        /\\_/\\        ",
            "       ( o.o )       ",
            "        = ^ =        ",
            "       /  ^ \\       ",
            "      |  ^ ^ |      ",
            "      |  | | |      ",
            "      |  | | |      ",
            "      `---' `---'    ",
            "         | |         ",
            "        ~ | | ~      ",
        ],
        [
            "        /\\_/\\        ",
            "       ( o.o )       ",
            "        = ^ =        ",
            "       /  ^ \\       ",
            "      |  ^ ^ ^|     ",
            "      |  | | | |    ",
            "      |  | | | |    ",
            "      `---' `---'    ",
            "         | |         ",
            "        ~ | | ~      ",
        ],
        [
            "        /\\_/\\        ",
            "       ( o.o )       ",
            "        = ^ =        ",
            "       /  ^ \\       ",
            "      |  ^ ^ |      ",
            "      |  | | |      ",
            "      |  | | |      ",
            "      `---' `---'    ",
            "         | |         ",
            "       ~ | | ~       ",
        ],
    ], frame_delay=0.8),

    CatState.THINKING: CatSprite(frames=[
        [
            "       /\\_/\\       ",
            "      ( @.@ )      ",
            "       = - =       ",
            "      /  ~ \\      ",
            "      |  ~ ~ |    ",
            "      |  | | |    ",
            "       \\____/      ",
            "        | |        ",
            "       ~ | | ~     ",
        ],
        [
            "       /\\_/\\       ",
            "      ( @.@ )      ",
            "       = - =       ",
            "      /  ~ \\      ",
            "      |  ~ ~ |    ",
            "      |  | | |    ",
            "       \\____/      ",
            "        | |        ",
            "       ~ | | ~     ",
        ],
    ], frame_delay=0.5),

    CatState.HAPPY: CatSprite(frames=[
        [
            "      /\\_/\\       ",
            "     ( ^.^ )      ",
            "      > ^ <       ",
            "     /  ^ \\      ",
            "    ★ ^ ^ ^ ★    ",
            "    ★ | | | ★    ",
            "    ★  | |  ★    ",
            "     ★ `---' ★   ",
            "      ★ | | ★    ",
            "     ★ ★ ★ ★ ★   ",
        ],
        [
            "      /\\_/\\       ",
            "     ( ^.^ )      ",
            "      > ^ <       ",
            "     /  ^ \\      ",
            "     ★ ^ ^ ^ ★   ",
            "     ★ | | | ★   ",
            "     ★ | | | ★   ",
            "      ★ `---' ★  ",
            "       ★ | | ★   ",
            "      ★ ★ ★ ★    ",
        ],
    ], frame_delay=0.3, loop=True),

    CatState.CURIOUS: CatSprite(frames=[
        [
            "      /\\  /\\     ",
            "     ( @.@ )     ",
            "      > o <      ",
            "     /  ~ \\     ",
            "    |  ~ ~ |    ",
            "    |  | | |    ",
            "    |  | | |    ",
            "     `---'      ",
            "      | |       ",
            "     ~ | | ~    ",
        ],
        [
            "     /\\   /\\    ",
            "    ( @.@ )     ",
            "     > o <      ",
            "    /  ~ \\     ",
            "   |  ~ ~ |    ",
            "   |  | | |    ",
            "   |  | | |    ",
            "    `---'      ",
            "     | |       ",
            "    ~ | | ~    ",
        ],
    ], frame_delay=0.4),

    CatState.WIZARD: CatSprite(frames=[
        [
            "     ✨ /\\_/\\ ✨   ",
            "     ( ◉.◉ )     ",
            "      > * <      ",
            "    ✨ / * \\ ✨  ",
            "   ✨ | * * | ✨  ",
            "   ✨ | | | | ✨  ",
            "   ✨  | | | ✨   ",
            "    ✨ `---' ✨   ",
            "      ✨ | | ✨   ",
            "      ✨ ✨ ✨ ✨   ",
        ],
        [
            "      ✨/\\_/\\✨    ",
            "     ( ◉.◉ )     ",
            "      > * <      ",
            "    ✨ / * \\ ✨  ",
            "   ✨ | * * | ✨  ",
            "   ✨ | | | | ✨  ",
            "   ✨  | | | ✨   ",
            "    ✨ `---' ✨   ",
            "      ✨ | | ✨   ",
            "       ✨ ✨ ✨    ",
        ],
    ], frame_delay=0.3),

    CatState.PETTING: CatSprite(frames=[
        [
            "    💗 /\\_/\\ 💗   ",
            "     ( ^.^ )      ",
            "    💗 > ^ < 💗  ",
            "    💗 / ^ \\ 💗 ",
            "   💗 | ^ ^ | 💗",
            "   💗 | | | | 💗",
            "    💗  | | |  💗",
            "     💗 `---' 💗 ",
            "      💗 | | 💗  ",
            "      💗 💗 💗 💗",
        ],
        [
            "     💗/\\_/\\💗   ",
            "     ( ^.^ )      ",
            "    💗 > ^ < 💗  ",
            "    💗 / ^ \\ 💗 ",
            "   💗 | ^ ^ | 💗",
            "   💗 | | | | 💗",
            "    💗  | | | 💗 ",
            "     💗 `---' 💗",
            "      💗 | | 💗  ",
            "      💗 💗 💗  ",
        ],
    ], frame_delay=0.2, loop=False),

    CatState.SLEEPING: CatSprite(frames=[
        [
            "      ()__()      ",
            "     ( -.- )      ",
            "      > z <       ",
            "     /  z \\      ",
            "    |  z z |     ",
            "    |  z z |     ",
            "     `----'       ",
            "      zZ zZ       ",
            "     zZ   zZ      ",
        ],
        [
            "      ()__()      ",
            "     ( -.- )      ",
            "      > Z <       ",
            "     /  z \\      ",
            "    |  z z |     ",
            "    |  z z |     ",
            "     `----'       ",
            "     zZ   zZ      ",
            "    zZ     zZ     ",
        ],
    ], frame_delay=1.5),
}


# Default sprite set
DEFAULT_SPRITES = CAT_SPRITES_SMALL
LARGE_SPRITES = CAT_SPRITES_LARGE