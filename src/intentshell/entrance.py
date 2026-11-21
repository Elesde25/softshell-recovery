"""Scuttle in Style — SoftShell terminal entrance (ANSI half-block pixel art).

Renders an in-place animated coastal cove with recognizable pixel-art palm trees,
coastal rocks, shimmering shoreline surf, and distinctive pixel-art versions of
all five approved Crab Crew mascots scuttling sideways with true four-leg
alternating planted-foot locomotion before settling, taking a brief arrival
beat (Sebashian's coffee sip), and delivering a contextual greeting.

Locomotion & timing guarantees:
  - Four clearly recognizable walking legs (two per side, clear center gap).
  - Alternating diagonal pairs: Pair A (L_outer, R_inner) vs Pair B (L_inner, R_outer)
    cycling 180° out of phase through plant -> push -> lift -> reach.
  - World-space planted footholds: each planted foot stays locked at its exact
    sand column (0 px slip) while the torso advances horizontally.
  - Returning swing legs visibly lift off the ground row (y=22 clear sand beneath).
  - Stable torso, coffee mug, face, hoodie, and claws at constant vertical alignment.
  - Stride length strictly synchronized with horizontal travel speed (v = stride * Hz),
    and gait frequency decoupled from total entrance duration.
  - Arrival choreography: walk -> all 4 feet planted -> brief coffee sip -> greeting.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import os
import random
import select
import shutil
import signal
import sys
import time
from typing import Dict, List, Optional, Tuple

from .config import MASCOT_ALIASES, MASCOTS, load_config

RGB = Tuple[int, int, int]
PixelGrid = List[List[Optional[RGB]]]

# Official SoftShell palette (docs/BRAND.md) + natural pixel-art shading
PALETTE: Dict[str, Optional[RGB]] = {
    ".": None,                  # transparent sky / background
    # Palm fronds (3 shades of tropical green)
    "G": (116, 198, 101),       # sunlit lime-palm highlight
    "g": (52, 152, 86),         # lush palm mid-green
    "d": (27, 102, 62),         # deep frond shadow
    # Palm trunk & coconuts
    "T": (186, 128, 72),        # sunlit palm bark segment
    "t": (138, 88, 44),         # shaded palm bark ring
    "c": (74, 45, 20),          # coconut cluster
    # Coastal rocks (anchored in SoftShell Deep Navy #1C344F + Mist #A8C2E0)
    "R": (152, 178, 204),       # sunlit boulder top facet
    "r": (94, 120, 148),        # slate rock midtone
    "k": (56, 78, 104),         # dark coastal basalt
    "n": (28, 52, 79),          # #1C344F deep navy shadow / horizon
    # Ocean & surf (#1C344F -> #3A90E2 -> #A8C2E0 -> #FFFDED)
    "O": (36, 92, 156),         # deep ocean water
    "o": (58, 144, 226),        # #3A90E2 official Accent Blue water
    "S": (98, 176, 242),        # sunlit shallow wave
    "f": (168, 194, 224),       # #A8C2E0 official Light Blue seafoam
    "F": (255, 253, 237),       # #FFFDED official Light Neutral whitecap / cream
    # Sandy shoreline
    "w": (196, 156, 108),       # wet shoreline sand
    "s": (232, 201, 154),       # warm sunlit beach sand
    "p": (212, 176, 126),       # textured mid sand / ripple
    "b": (178, 140, 94),        # small beach pebble
    # Shared character details
    "W": (255, 253, 237),       # crisp white / cream (#FFFDED)
    "K": (20, 24, 33),          # jet black / pupils / outlines
    "H": (46, 54, 72),          # black hoodie charcoal (visible on dark & light terminals)
    "h": (148, 163, 184),       # hoodie drawstrings / collar trim
    "M": (214, 206, 192),       # coffee mug shaded side
    "e": (72, 40, 20),          # dark espresso in mug
    "m": (188, 214, 238),       # rising coffee steam wisp
    # Sebashian (Coral Red #F54747 + burned-out shading)
    "C": (245, 71, 71),         # #F54747 official Primary Coral shell
    "x": (192, 46, 46),         # shaded red carapace / legs
    "E": (132, 26, 30),         # heavy droopy exhausted eyelids
    # Crabigail (Regal Purple / Burgundy + gold/cream cat-eye frames)
    "P": (178, 102, 224),       # bright orchid-purple shell highlight
    "u": (132, 58, 180),        # rich purple carapace
    "U": (86, 34, 126),         # deep burgundy-plum blazer
    "B": (228, 196, 252),       # raised eyebrow / lavender highlight
    "Y": (244, 204, 76),        # gold accent / frame / studs
    # Shellvis (Rockstar pompadour + gold shades + crimson-gold shell)
    "J": (44, 54, 84),          # glossy midnight pompadour (contrasts dark sky)
    "j": (96, 134, 222),        # glossy rockabilly pompadour highlight wave
    "V": (236, 98, 52),         # vibrant rockstar orange-red shell
    "v": (184, 68, 34),         # shaded rockstar legs
    # Clawrence (Ancient Unix Veteran — sea-teal + gray mustache + cardigan)
    "L": (102, 170, 164),       # weathered sea-teal carapace highlight
    "l": (64, 118, 114),        # shaded veteran teal
    "Z": (234, 240, 246),       # bushy silver-white mustache
    "z": (154, 168, 184),       # gray mustache shadow / wire glasses
    "D": (132, 108, 78),        # knit cardigan warm olive-brown
    "a": (86, 68, 48),          # cardigan rib / button placket
    # Shelly (Turquoise shell + warm peach/coral crab + flower + soft cardigan)
    "Q": (64, 204, 196),        # bright turquoise shell
    "q": (38, 148, 142),        # shaded turquoise carapace
    "A": (248, 150, 138),       # warm peach-coral face/claws/legs
    "i": (218, 104, 96),        # deeper coral-peach shade / smile
    "I": (255, 110, 152),       # hibiscus flower petals
    "N": (214, 200, 248),       # soft lavender-cream cardigan
}

SCENE_W = 66
SCENE_H = 24  # 24 vertical pixels = 12 terminal rows via half-blocks

# Physical gait constants (invariant with respect to total entrance duration!)
# Anatomical match: 3px-tall legs have natural max reach |fx - hx| <= 3, so a 4.0px
# full-cycle stride (±1.0px per half-stride around neutral) keeps every leg 100%
# 8-connected to its hip socket with zero detached pixels and zero sand slip.
STRIDE_PX = 4.0              # World pixels traveled per full 2-pair gait cycle
GAIT_HZ = 3.0                # Constant gait frequency (cycles/sec), decoupled from duration
WALK_SPEED_PX_S = STRIDE_PX * GAIT_HZ  # 12.0 px/s — strictly synchronized with stride length
STAGE_END_X = 23             # Center-stage target X on the 66-col sandy beach
MAX_WALK_DIST_PX = 16.0      # Enters from left rocks (x=7 -> x=23) on standard/long runs
TORSO_Y_TOP = 10             # Constant even row alignment (rows 10..19) for rock-stable torso
GROUND_Y = 22                # Sand contact row for planted feet (row 23 is foreground sand)

# Four walking leg geometry relative to sprite left edge (width 19):
#   2 clearly separated legs on left side + clear center gap + 2 clearly separated legs on right side
#   Alternating diagonal pairs:
#     Pair A (phase 0.0): Leg 0 (L_outer) + Leg 2 (R_inner)
#     Pair B (phase 0.5): Leg 1 (L_inner) + Leg 3 (R_outer)
LEG_SPECS: Tuple[Tuple[str, str, int, int, float], ...] = (
    # (side, pair, hip_dx, neutral_foot_dx, phase_offset)
    ("left",  "A", 4,  2,  0.0),
    ("left",  "B", 7,  6,  0.5),
    ("right", "A", 11, 12, 0.0),
    ("right", "B", 14, 16, 0.5),
)

SETTLED_FOOT_DX: Tuple[int, int, int, int] = (2, 6, 12, 16)

MASCOT_LEG_COLORS: Dict[str, Tuple[str, str]] = {
    "sebashian": ("C", "x"),
    "crabigail": ("P", "u"),
    "shellvis":  ("V", "v"),
    "clawrence": ("L", "l"),
    "shelly":    ("A", "i"),
}

# Character-specific arrival gestures (coffee sipping is strictly exclusive to Sebashian)
MASCOT_ARRIVAL_GESTURES: Dict[str, str] = {
    "sebashian": "coffee_sip",
    "crabigail": "pearl_poise",
    "shellvis":  "encore_flourish",
    "clawrence": "glasses_adjust",
    "shelly":    "welcome_wave",
}

# Legendary Blooper Entrance — "The Caffeinated Crustacean" (preserved v0.6.6 heritage bug)
DEFAULT_BLOOPER_PROBABILITY = 0.001  # 0.1% (1 in 1,000) on eligible animated Sebashian launches
BLOOPER_EVENT_NAME = "The Caffeinated Crustacean"
BLOOPER_ACHIEVEMENT_ID = "grounds_for_concern"
BLOOPER_ACHIEVEMENT_TITLE = "Grounds for Concern"
BLOOPER_ACHIEVEMENT_DESC = "Witness Sebashian experience a Java runtime error."
BLOOPER_JRE_LORE = "JRE = Java: Excessive. Running: Erratic. Environment: Hostile."
BLOOPER_DEFAULT_LINE = "I'll switch to decaf when you switch to competent."
BLOOPER_PROFESSIONAL_LINE = "I'm not addicted to caffeine. It's a required dependency."
BLOOPER_SUPPORTIVE_LINE = "Whoa — way too much espresso! Let me steady my claws; we've got this!"
BLOOPER_THEATRICAL_WARNINGS: Tuple[str, str, str] = (
    "[WARNING] Caffeine saturation: 317%",
    "[WARNING] Locomotion driver unstable",
    "[INFO] Switching to emergency scuttle protocol",
)
YELLOW_ANSI = "\x1b[38;2;244;204;76m"

# ANSI formatting constants for text lines below pixel canvas
CORAL_ANSI = "\x1b[38;2;245;71;71m"
NAVY_ANSI = "\x1b[38;2;28;52;79m"
BLUE_ANSI = "\x1b[38;2;58;144;226m"
MIST_ANSI = "\x1b[38;2;168;194;224m"
RESET = "\x1b[0m"
BOLD = "\x1b[1m"
DIM = "\x1b[2m"

# Mascot-specific metadata & greetings (all 5 approved mascots)
MASCOT_ENTRANCES: Dict[str, dict] = {
    "sebashian": {
        "name": "Sebashian",
        "color": "\x1b[38;2;245;71;71m",
        "art": "🦀☕",
        "greetings": [
            "Great. Another human. Let's get you educated so I can go home.",
            "Morning. Coffee's cold. Your PATH isn't. Let's make this quick.",
            "Oh. It's you. I was enjoying the quiet.",
        ],
        "rare": "Release the Kraken. I'm done. Oh wait—you're back. *sips cold coffee*",
    },
    "crabigail": {
        "name": "Crabigail",
        "color": "\x1b[38;2;168;92;212m",
        "art": "🦀👓",
        "greetings": [
            "Oh, darling. You've returned. Shall we make your terminal presentable?",
            "Interesting choice to come back. Was that intentional?",
            "My pearls! You're here. Let's tidy up after your last session.",
        ],
        "rare": "Mother of pearl... you again? I had just alphabetized my absence.",
    },
    "shellvis": {
        "name": "Shellvis",
        "color": "\x1b[38;2;244;204;76m",
        "art": "🦀🕶️",
        "greetings": [
            "Well, bless my barnacles, baby — Shellvis has entered the building!",
            "Thank you. Thank you very much. You're here for the encore!",
            "A little less compilation, a little more action, baby!",
        ],
        "rare": "SHELLVIS HAS LEFT THE BUILDING… psyche, baby! Ready for the encore!",
    },
    "clawrence": {
        "name": "Clawrence",
        "color": "\x1b[38;2;98;164;158m",
        "art": "🦀🧶",
        "greetings": [
            "Back again, kid. Bet you still haven't read the man page.",
            "Forty years of Unix, and here we are again. Let's get to work.",
            "Hmph. Shell's warm, pipes are clean. Don't bloat it.",
        ],
        "rare": "Back in my day, we had no pixel entrances—just a cursor and gratitude.",
    },
    "shelly": {
        "name": "Shelly",
        "color": "\x1b[38;2;248;148;136m",
        "art": "🦀🌸",
        "greetings": [
            "Hi there! It's Shelly — take a breath, we'll figure everything out together!",
            "Welcome back! One command at a time — you've totally got this!",
            "Hard commands, soft landing! Ready whenever you are!",
        ],
        "rare": "Look at you showing up and learning! Honestly, you're already doing amazing!",
    },
}


# ---------------------------------------------------------------------------
# Approved coastal scenery (66 x 24) — palm trees, rocks, ocean surf & sand
# ---------------------------------------------------------------------------

_BASE_TOP_15 = [
    ".........GGG..........................................GGG.........",  # 00
    "....GGGGGGggGGGG..................................GGGGggGGGGGG....",  # 01
    "..GGGggggdddgggGGG..............................GGGgggdddggggGGG..",  # 02
    ".GGggd..GGGGggddgGG............................GGgddggGGGG..dggGG.",  # 03
    ".Ggd..GGGggggGG..dgG..........................Ggd..GGggggGGG..dgG.",  # 04
    "..d..GGggdcccggGG..d..........................d..GGggcccdggGG..d..",  # 05
    "....GGgd.ccTc.dggGG............................GGggd.cTcc.dgGG....",  # 06
    "...Ggd..d.tTt..d.dgG..........................Ggd.d..tTt.d..dgG...",  # 07
    "...d...d..Tt........d........................d........tT..d...d...",  # 08
    ".........tT............................................Tt.........",  # 09
    "........Tt..............................................tT........",  # 10
    ".......tT................................................Tt.......",  # 11
    "......Tt..................................................tT......",  # 12
    ".....tT....................................................Tt.....",  # 13
    "....TtT....................................................tTt....",  # 14
]

_BASE_SHORE_9 = [
    "nnnntTtnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnntTtnnnn",  # 15 horizon
    "..RRrTtrOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOOrtTrRR..",  # 16 deep sea + rock tops
    ".RRRrkkrrooooooooooSSooooooooooooSSooooooooooooSSoooooooooorrkkrRR",  # 17 coastal rocks + Accent Blue sea
    "kRRrrkknnooooSSooooooooooSSooooooooooooSSooooooooooSSoooooonnkkrRR",  # 18 boulders + shallow waves
    "kkrrkkknnffffFFffffffffffFFffffffffffffFFffffffffffFFffffffnnkkrkk",  # 19 seafoam surf + tide rocks
    "kknnknnwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwwnnknn",  # 20 wet sand + rock base
    ".nnnnsssssssssppssssssssssssssssppssssssssssssssssppssssssssssnnn.",  # 21 dry warm sand
    "ssssssssssbsssppppppssssssssssssppppppssssssssssssppppppsssbssssss",  # 22 sandy beach stage
    "sssspppppssssssssssssssssppppppssssssssssssssppppppsssssssssspppps",  # 23 foreground sand
]


def _build_background(wave_phase: int = 0) -> PixelGrid:
    """Build 66x24 background pixel grid with subtle wave & palm-tip motion."""
    grid: PixelGrid = []
    breeze = (wave_phase // 3) % 2

    for y, row_str in enumerate(_BASE_TOP_15):
        chars = list(row_str)
        if breeze == 1 and y in (4, 7, 8):
            shifted = list("." * SCENE_W)
            for x, ch in enumerate(chars):
                if ch in ("G", "g", "d"):
                    nx = x + 1 if x < 22 else (x - 1 if x > 43 else x)
                    if 0 <= nx < SCENE_W:
                        shifted[nx] = ch
                elif ch != ".":
                    shifted[x] = ch
            chars = shifted
        grid.append([PALETTE[ch] for ch in chars])

    for dy, row_str in enumerate(_BASE_SHORE_9):
        y = 15 + dy
        chars = list(row_str)
        if y in (17, 18):
            for x in range(9, 57):
                if chars[x] in ("o", "S"):
                    v = (x + wave_phase * 2 + (y * 5)) % 14
                    chars[x] = "S" if v in (0, 1, 2) else "o"
        elif y == 19:
            for x in range(9, 57):
                if chars[x] in ("f", "F"):
                    v = (x - wave_phase * 2) % 11
                    chars[x] = "F" if v in (0, 1, 2, 3) else "f"
        elif y == 20 and (wave_phase % 4 in (1, 2)):
            for x in range(11, 55):
                if (x + wave_phase) % 9 in (0, 1):
                    chars[x] = "f"
        grid.append([PALETTE[ch] for ch in chars])

    return grid


# ---------------------------------------------------------------------------
# Approved mascot sprites (19x13) with clean 10-row upper torsos (rows 0..9)
# and 4 distinct walking legs (2 left, 2 right) on rows 10..12.
# ---------------------------------------------------------------------------

SPRITES: Dict[str, Dict[str, List[str]]] = {
    # 1. SEBASHIAN — Red crab, open pincer claw, black hoodie w/ drawstrings,
    #    half-closed exhausted eyes, visible scowl, oversized coffee mug + steam.
    #    Rows 0..9 preserve the stable torso/mug/face/claws with zero stray hem spurs;
    #    rows 10..12 depict 4 clearly separated legs (2 per side) in alternating pairs.
    "sebashian": {
        "walk_a": [
            "C.C............m..m",  # 00 open crab pincer + curling coffee steam
            "CCC..CCCCCCCCC..m..",  # 01 left claw + red shell dome + steam
            ".CC.EEEEE.EEEEE..m.",  # 02 heavy droopy exhausted eyelids
            "..x.CWWKCCCWWKC....",  # 03 half-closed tired eyes
            "...CCCCCCCCCCCCC...",  # 04 red crab face + eye bags
            "...CCCCKKKKKCCCCWW.",  # 05 permanent flat scowl + mug lip
            "...xCCKKKKKKKCCWeeW",  # 06 downturned frown + dark espresso top
            "...HHHHHHHHHHHHWWMW",  # 07 black hoodie + oversized mug + handle
            "...xHHHhHHHhHHHWWW.",  # 08 hoodie drawstrings + mug body (stable torso)
            "....HHHHHHHHHHHMMM.",  # 09 clean hoodie hem + mug base (no 5th-leg spur)
            "..CC.CC.....CC.CC..",  # 10 4 distinct legs: Pair A planted, Pair B lifted!
            "..x...x.....x....x.",  # 11 Pair B feet lifted off ground row 12
            "..x.........x......",  # 12 Only Pair A (L_outer, R_inner) touches sand!
        ],
        "walk_b": [
            "C.C.............m..",  # 00 stable open pincer + alternating steam curl
            "CCC..CCCCCCCCC.m..m",  # 01 stable claw + dome + steam
            ".CC.EEEEE.EEEEE..m.",  # 02 stable droopy eyelids
            "..x.CWWKCCCWWKC....",  # 03 stable tired eyes
            "...CCCCCCCCCCCCC...",  # 04 stable red face
            "...CCCCKKKKKCCCCWW.",  # 05 stable scowl + mug lip
            "...xCCKKKKKKKCCWeeW",  # 06 stable frown + espresso
            "...HHHHHHHHHHHHWWMW",  # 07 stable hoodie + mug + handle
            "...xHHHhHHHhHHHWWW.",  # 08 stable hoodie drawstrings + mug
            "....HHHHHHHHHHHMMM.",  # 09 clean hoodie hem + mug base
            "..CC..C.....CC..CC.",  # 10 4 distinct legs: Pair B planted, Pair A lifted!
            ".x...x.......x...x.",  # 11 Pair A feet lifted off ground row 12
            ".....x...........x.",  # 12 Only Pair B (L_inner, R_outer) touches sand!
        ],
        "sip": [
            "C.C............m.m.",  # 00 open pincer + steam rising from sip
            "CCC..CCCCCCCCC..m..",  # 01 claw + shell + steam
            ".CC.EEEEE.EEEEE....",  # 02 exhausted eyelids
            "..x.CWWKCCCWWKC.WW.",  # 03 raises mug to mouth for a brief coffee sip!
            "...CCCCCCCCCCCCWeeW",  # 04 red face + tilted espresso rim at mouth
            "...CCCCKKKKKCCCWWMW",  # 05 preserved flat scowl sipping + mug + handle
            "...xCCKKKKKKCCCWWW.",  # 06 preserved frown + raised mug body
            "...HHHHHHHHHHHHMMM.",  # 07 black hoodie + raised mug base
            "...xHHHhHHHhHHHx...",  # 08 hoodie drawstrings
            "....HHHHHHHHHHH....",  # 09 hoodie kangaroo pocket
            "...C..C.....C..C...",  # 10 all 4 legs symmetrically planted
            "..x...x.....x...x..",  # 11
            "..x...x.....x...x..",  # 12 all 4 feet planted on sand during sip
        ],
        "idle": [
            "C.C............m..m",  # 00 open pincer + steady steam wisps
            "CCC..CCCCCCCCC..m..",  # 01 claw + shell + steam
            ".CC.EEEEE.EEEEE..m.",  # 02 exhausted eyelids
            "..x.CWWKCCCWWKC....",  # 03 tired gaze (post-sip relaxed hold)
            "...CCCCCCCCCCCCC...",  # 04 red face
            "...CCCCKKKKKCCCCWW.",  # 05 permanent scowl + mug lip
            "...xCCKKKKKKKCCWeeW",  # 06 downturned frown + dark espresso
            "...HHHHHHHHHHHHWWMW",  # 07 black hoodie + mug + handle
            "...xHHHhHHHhHHHWWW.",  # 08 hoodie drawstrings + mug body
            "....HHHHHHHHHHHMMM.",  # 09 hoodie hem + mug base
            "..CC.CC.....CC.CC..",  # 10 4 distinct legs (2 left, 2 right)
            ".x...x.......x...x.",  # 11
            ".x...x.......x...x.",  # 12 all 4 feet firmly planted on sand
        ],
    },

    # 2. CRABIGAIL — Purple/burgundy perfectionist, sharp upturned cat-eye
    #    glasses, raised judgmental eyebrow, pursed lips, pearl necklace.
    "crabigail": {
        "walk_a": [
            "P.P..BBBB........P.",
            "PPP.uPPPPPPPPPP.P.P",
            ".PPWWYYYYWWYYYYWWPP",
            "..u.WYWKKWYYWKKWYW.",
            "...uWWYYYYWWYYYYWW.",
            "...uPPPPPPPPPPPPPu.",
            "...uuPPPPKKKPPPPuu.",
            "....UUUUUUUUUUUUU..",
            "...uUUUWUWUWUWUUUu.",
            "....UUUUUUUUUUUUU..",
            "..PP.PP.....PP.PP..",
            "..u...u.....u....u.",
            "..u.........u......",
        ],
        "walk_b": [
            "P.P..BBBB........P.",
            "PPP.uPPPPPPPPPP.P.P",
            ".PPWWYYYYWWYYYYWWPP",
            "..u.WYWKKWYYWKKWYW.",
            "...uWWYYYYWWYYYYWW.",
            "...uPPPPPPPPPPPPPu.",
            "...uuPPPPKKKPPPPuu.",
            "....UUUUUUUUUUUUU..",
            "...uUUUWUWUWUWUUUu.",
            "....UUUUUUUUUUUUU..",
            "..PP..P.....PP..PP.",
            ".u...u.......u...u.",
            ".....u...........u.",
        ],
        "sip": [
            "P.P...BBBB.........",
            "PPP.uPPPPPPPPPP....",
            ".PPWWYYYYWWYYYYWWP.",
            "..u.WYWKKWYYWKKWYPP",
            "...uWWYYYYWWYYYYWWu",
            "...uPPPPPPPPPPPPP..",
            "...uuPPPPKKKPPPPPP.",
            "....UUUUUUUUUUUUPP.",
            "...uUUUWUWUWUWUUu..",
            "....UUUUUUUUUUUUU..",
            "..PP.PP.....PP.PP..",
            ".u...u.......u...u.",
            ".u...u.......u...u.",
        ],
        "idle": [
            "P.P..BBBB.......P.P",
            "PPP.uPPPPPPPPPP.PPP",
            ".PPWWYYYYWWYYYYWWPP",
            "..u.WYWKKWYYWKKWYWu",
            "...uWWYYYYWWYYYYWW.",
            "...uPPPPPPPPPPPPPu.",
            "...uuPPPPKKKPPPPuu.",
            "....UUUUUUUUUUUUU..",
            "...uUUUWUWUWUWUUUu.",
            "....UUUUUUUUUUUUU..",
            "..PP.PP.....PP.PP..",
            ".u...u.......u...u.",
            ".u...u.......u...u.",
        ],
    },

    # 3. SHELLVIS — Towering glossy pompadour, oversized gold sunglasses,
    #    high-collared white & gold rockstar outfit, cocky smirk, encore claws.
    "shellvis": {
        "walk_a": [
            ".....jjJJJJjjjJ....",
            "....jJJJJjjjjJJJj..",
            "V.V.JJJJJJJJJJJJ...",
            "VVV.YYYYYYYYYYYYV.V",
            ".VV.YKKoKYYKKoKYVVV",
            "..v.YYYYYYYYYYYY.v.",
            "...VVVVVVWWWWKVVV..",
            "..WWYVVVVVVVVVVYWW.",
            "..WYWWWWWCYWWWWWWYW",
            "....WWWWYYYYWWWW...",
            "..VV.VV.....VV.VV..",
            "..v...v.....v....v.",
            "..v.........v......",
        ],
        "walk_b": [
            ".....jjJJJJjjjJ....",
            "....jJJJJjjjjJJJj..",
            "V.V.JJJJJJJJJJJJ...",
            "VVV.YYYYYYYYYYYYV.V",
            ".VV.YKKoKYYKKoKYVVV",
            "..v.YYYYYYYYYYYY.v.",
            "...VVVVVVWWWWKVVV..",
            "..WWYVVVVVVVVVVYWW.",
            "..WYWWWWWCYWWWWWWYW",
            "....WWWWYYYYWWWW...",
            "..VV..V.....VV..VV.",
            ".v...v.......v...v.",
            ".....v...........v.",
        ],
        "sip": [
            "V.V..jjJJJJjjjJ.V.V",
            "VVV.jJJJJjjjjJJJVVV",
            ".VV.JJJJJJJJJJJJ.VV",
            "..v.YYYYYYYYYYYY.v.",
            "....YWWoKYYWWoKY...",
            "....YYYYYYYYYYYY...",
            "...VVVVVVWWWWKVVV..",
            "..WWYVVVVVVVVVVYWW.",
            "..WYWWWWWCYWWWWWWYW",
            "....WWWWYYYYWWWW...",
            "..VV.VV.....VV.VV..",
            ".v...v.......v...v.",
            ".v...v.......v...v.",
        ],
        "idle": [
            ".....jjJJJJjjjJ.V.V",
            "....jJJJJjjjjJJJVVV",
            "V.V.JJJJJJJJJJJJ.VV",
            "VVV.YYYYYYYYYYYY.v.",
            ".VV.YKKoKYYKKoKY...",
            "..v.YYYYYYYYYYYY...",
            "...VVVVVVWWWWKVVV..",
            "..WWYVVVVVVVVVVYWW.",
            "..WYWWWWWCYWWWWWWYW",
            "....WWWWYYYYWWWW...",
            "..VV.VV.....VV.VV..",
            ".v...v.......v...v.",
            ".v...v.......v...v.",
        ],
    },

    # 4. CLAWRENCE — Ancient Unix Veteran: sea-teal shell, furrowed grumpy brow,
    #    low wire-rimmed reading glasses, wide bushy gray mustache, knit cardigan.
    "clawrence": {
        "walk_a": [
            "L.L..llllllllll.L.L",
            "LLL.llLLlLLlLLllLLL",
            ".LL.zzzzzzzzzzzzLL.",
            "..l.zWWKzzzzWWKz.l.",
            "...lzzzzLLLLzzzz...",
            "...LLZZZZZZZZZZLL..",
            "..lZZZZzzzzzzZZZZl.",
            "...DDDDDDaDDDDDD...",
            "...lDDDDDWDWDDDDl..",
            "....DDDDDDaDDDDD...",
            "..LL.LL.....LL.LL..",
            "..l...l.....l....l.",
            "..l.........l......",
        ],
        "walk_b": [
            "L.L..llllllllll.L.L",
            "LLL.llLLlLLlLLllLLL",
            ".LL.zzzzzzzzzzzzLL.",
            "..l.zWWKzzzzWWKz.l.",
            "...lzzzzLLLLzzzz...",
            "...LLZZZZZZZZZZLL..",
            "..lZZZZzzzzzzZZZZl.",
            "...DDDDDDaDDDDDD...",
            "...lDDDDDWDWDDDDl..",
            "....DDDDDDaDDDDD...",
            "..LL..L.....LL..LL.",
            ".l...l.......l...l.",
            ".....l...........l.",
        ],
        "sip": [
            "L.L..llllllllll....",
            "LLL.llLLlLLlLLll...",
            ".LL.zzzzzzzzzzzzLL.",
            "..l.zWWKzzzzWWKzLLL",
            "...lzzzzLLLLzzzzLL.",
            "...LLZZZZZZZZZZLL..",
            "..lZZZZZZZZZZZZZZl.",
            "...DDDDDDaDDDDDD...",
            "...lDDDDDaWDDDDDl..",
            "....DDDDDDaDDDDD...",
            "..LL.LL.....LL.LL..",
            ".l...l.......l...l.",
            ".l...l.......l...l.",
        ],
        "idle": [
            "L.L..llllllllll.L.L",
            "LLL.llLLlLLlLLllLLL",
            ".LL.zzzzzzzzzzzz.LL",
            "..l.zWWKzzzzWWKz.l.",
            "...lzzzzLLLLzzzz...",
            "...LLZZZZZZZZZZLL..",
            "..lZZZZzzzzzzZZZZl.",
            "...DDDDDDaDDDDDD...",
            "...lDDDDDaWDDDDDl..",
            "....DDDDDDaDDDDD...",
            "..LL.LL.....LL.LL..",
            ".l...l.......l...l.",
            ".l...l.......l...l.",
        ],
    },

    # 5. SHELLY — Chief Encouragement Officer: turquoise shell, hibiscus flower
    #    in hair, warm peach/coral crab, friendly cat-eye glasses, soft cardigan.
    "shelly": {
        "walk_a": [
            "A.A........IIYII...",
            "AAA..QQQQQQQIII.A.A",
            ".AA.qQQQQQQQQQQqAAA",
            "..iWWqqWWqqWWqqWWi.",
            "...WWKKWWAAWWKKWW..",
            "...WWAAAAWWAAAAWW..",
            "...iAAiAAAAAAiAAi..",
            "....AAAiiiiiiAAA...",
            "...iNNNNNAAANNNNi..",
            "....NNNNNNNNNNNN...",
            "..AA.ii.....ii.AA..",
            "..i...i.....i....i.",
            "..i.........i......",
        ],
        "walk_b": [
            "A.A........IIYII...",
            "AAA..QQQQQQQIII.A.A",
            ".AA.qQQQQQQQQQQqAAA",
            "..iWWqqWWqqWWqqWWi.",
            "...WWKKWWAAWWKKWW..",
            "...WWAAAAWWAAAAWW..",
            "...iAAiAAAAAAiAAi..",
            "....AAAiiiiiiAAA...",
            "...iNNNNNAAANNNNi..",
            "....NNNNNNNNNNNN...",
            "..AA..i.....ii..AA.",
            ".i...i.......i...i.",
            ".....i...........i.",
        ],
        "sip": [
            ".A.A.......IIWII.A.",
            ".AAA.QQQQQQQIII.A.A",
            "..AAqQQQQQQQQQQqAAA",
            "..iWWqqWWqqWWqqWWi.",
            "...WWKKWWAAWWKKWW..",
            "...WWAAAAWWAAAAWW..",
            "...iAAWAAAAAAWAAi..",
            "....AAiiiiiiiiAA...",
            "...iNNNNNAAANNNNi..",
            "....NNNNNNNNNNNN...",
            "..AA.ii.....ii.AA..",
            ".i...i.......i...i.",
            ".i...i.......i...i.",
        ],
        "idle": [
            "A.A........IIYIIA.A",
            "AAA..QQQQQQQIII.AAA",
            ".AA.qQQQQQQQQQQq.AA",
            "..iWWqqWWqqWWqqWWi.",
            "...WWKKWWAAWWKKWW..",
            "...WWAAAAWWAAAAWW..",
            "...iAAiAAAAAAiAAi..",
            "....AAAiiiiiiAAA...",
            "...iNNNNNAAANNNNi..",
            "....NNNNNNNNNNNN...",
            "..AA.ii.....ii.AA..",
            ".i...i.......i...i.",
            ".i...i.......i...i.",
        ],
    },
}

# Authentic preserved v0.6.6 (commit 5f8c3c0) Sebashian sprites for the rare
# "The Caffeinated Crustacean" blooper entrance: hoodie hem spur + 5 synchronized
# windshield-wiper legs + 1px vertical torso bounce (y_top=9 on walk_b vs 10 on walk_a).
BLOOPER_SEBASHIAN_SPRITES: Dict[str, List[str]] = {
    "walk_a": [
        "C.C............m..m",
        "CCC..CCCCCCCCC..m..",
        ".CC.EEEEE.EEEEE..m.",
        "..x.CWWKCCCWWKC....",
        "...CCCCCCCCCCCCC...",
        "...CCCCKKKKKCCCCWW.",
        "...xCCKKKKKKKCCWeeW",
        "...HHHHHHHHHHHHWWMW",
        "..xxHHHhHHHhHHHWWW.",
        ".xx..HHHHHHHHH.MMM.",
        "xx..xx..xx..xx.....",
        "x..xx..xx..xx......",
        "...x...x...x.......",
    ],
    "walk_b": [
        "C.C.............m..",
        "CCC..CCCCCCCCC.m..m",
        ".CC.EEEEE.EEEEE..m.",
        "..x.CWWKCCCWWKC....",
        "...CCCCCCCCCCCCC...",
        "...CCCCKKKKKCCCCWW.",
        "...xCCKKKKKKKCCWeeW",
        "...HHHHHHHHHHHHWWMW",
        "...xHHHhHHHhHHHWWW.",
        "..x..HHHHHHHHH.MMM.",
        "...xx..xx..xx..xx..",
        "....xx..xx..xx..xx.",
        ".....x...x...x...x.",
    ],
    "sip": SPRITES["sebashian"]["sip"],
    "idle": [
        "C.C............m..m",
        "CCC..CCCCCCCCC..m..",
        ".CC.EEEEE.EEEEE..m.",
        "..x.CWWKCCCWWKC....",
        "...CCCCCCCCCCCCC...",
        "...CCCCKKKKKCCCCWW.",
        "...xCCKKKKKKKCCWeeW",
        "...HHHHHHHHHHHHWWMW",
        "...xHHHhHHHhHHHWWW.",
        "....HHHHHHHHHHHMMM.",
        "...CC.CC...CC.CC...",
        "..xx..x.....x..xx..",
        ".x....x.....x....x.",
    ],
}


# ---------------------------------------------------------------------------
# Four-leg alternating planted-foot kinematics
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class LegState:
    leg_index: int      # 0=L_outer, 1=L_inner, 2=R_inner, 3=R_outer
    side: str           # "left" | "right"
    pair: str           # "A" | "B"
    phase: str          # "plant" | "push" | "lift" | "reach" | "planted"
    hip_world_x: int    # world X of hip attachment at bottom of torso (y=19)
    foot_world_x: int   # world X of foot tip (locked invariant during plant & push!)
    foot_world_y: int   # world Y of foot tip (22 = sand ground; 20..21 = lifted in air)
    grounded: bool      # True iff foot is touching the sand (y == GROUND_Y)
    step_index: int     # integer stride index (proves 0 px slip across same step_index)


@dataclass(frozen=True)
class AnimationFrame:
    frame_index: int
    time_s: float
    body_x: float
    crab_x: int
    stage: str          # "walk" | "planted" | "sip" | "greet"
    pose: str           # "walk_a" | "walk_b" | "sip" | "idle"
    wave_phase: int
    show_greeting: bool
    legs: Tuple[LegState, LegState, LegState, LegState]
    torso_y_top: int = TORSO_Y_TOP
    blooper_legacy_sprite: bool = False


def _compute_walking_legs(start_x: float, body_x: float) -> Tuple[LegState, LegState, LegState, LegState]:
    """Compute world-anchored 4-leg states for continuous horizontal position `body_x`.

    During stance (`0.0 <= phi < 0.5`), `foot_world_x` depends ONLY on integer `step_k`
    (`stance_start_body_x + neutral_dx + reach_ahead`), so each planted foot remains
    100% stationary relative to the sand while `body_x` advances rightward.
    During swing (`0.5 <= phi < 1.0`), the foot visibly lifts off `GROUND_Y` (to y=20..21)
    and arcs forward to the next sand foothold (`prev_foot_x + STRIDE_PX`).
    """
    crab_x = int(round(body_x))
    dist = max(0.0, body_x - start_x)
    cycle_pos = dist / STRIDE_PX
    reach_ahead = 1.0  # half of 2.0 px half-stride -> symmetrical [+1.0 -> -1.0] plant-to-push

    states: List[LegState] = []
    for idx, (side, pair, hip_dx, neutral_dx, phase_offset) in enumerate(LEG_SPECS):
        hip_wx = crab_x + hip_dx
        u = cycle_pos + phase_offset
        step_k = math.floor(u)
        phi = u - step_k  # [0.0, 1.0)

        stance_start_x = start_x + (step_k - phase_offset) * STRIDE_PX
        cur_foothold_x = int(round(stance_start_x + neutral_dx + reach_ahead))

        if phi < 0.5:
            # Stance on sand: `cur_foothold_x` is strictly constant for this `step_k`!
            phase_name = "plant" if phi < 0.20 else "push"
            states.append(
                LegState(
                    leg_index=idx,
                    side=side,
                    pair=pair,
                    phase=phase_name,
                    hip_world_x=hip_wx,
                    foot_world_x=cur_foothold_x,
                    foot_world_y=GROUND_Y,
                    grounded=True,
                    step_index=step_k,
                )
            )
        else:
            # Swing in air: lift visibly off sand (y=20..21) and reach forward to next foothold
            next_stance_start_x = start_x + ((step_k + 1) - phase_offset) * STRIDE_PX
            next_foothold_x = int(round(next_stance_start_x + neutral_dx + reach_ahead))
            swing_u = (phi - 0.5) / 0.5  # 0.0 -> 1.0
            smooth_u = swing_u * swing_u * (3.0 - 2.0 * swing_u)
            raw_air_x = int(round(cur_foothold_x + (next_foothold_x - cur_foothold_x) * smooth_u))
            # Keep lifted foot anatomically connected to hip (|air_x - hip_wx| <= 2)
            air_x = max(hip_wx - 2, min(hip_wx + 2, raw_air_x))
            air_y = 20 if (0.20 <= swing_u <= 0.65) else 21
            phase_name = "lift" if swing_u < 0.5 else "reach"
            states.append(
                LegState(
                    leg_index=idx,
                    side=side,
                    pair=pair,
                    phase=phase_name,
                    hip_world_x=hip_wx,
                    foot_world_x=air_x,
                    foot_world_y=air_y,
                    grounded=False,
                    step_index=step_k,
                )
            )

    return (states[0], states[1], states[2], states[3])


def _compute_settled_legs(crab_x: int = STAGE_END_X) -> Tuple[LegState, LegState, LegState, LegState]:
    """Return balanced 4-leg stance with all four feet firmly planted on the sand."""
    states: List[LegState] = []
    for idx, (side, pair, hip_dx, _, _) in enumerate(LEG_SPECS):
        states.append(
            LegState(
                leg_index=idx,
                side=side,
                pair=pair,
                phase="planted",
                hip_world_x=crab_x + hip_dx,
                foot_world_x=crab_x + SETTLED_FOOT_DX[idx],
                foot_world_y=GROUND_Y,
                grounded=True,
                step_index=999,
            )
        )
    return (states[0], states[1], states[2], states[3])


def _draw_kinematic_legs(
    grid: PixelGrid,
    mascot: str,
    legs: Tuple[LegState, LegState, LegState, LegState],
) -> None:
    """Rasterize 4 articulated 2-segment crab legs onto rows 20..22 of the 66x24 grid."""
    hi_key, lo_key = MASCOT_LEG_COLORS.get(mascot, ("C", "x"))
    col_hi = PALETTE[hi_key]
    col_lo = PALETTE[lo_key]
    h = len(grid)
    w = len(grid[0]) if h else 0

    def _put(px: int, py: int, col: Optional[RGB]) -> None:
        if col is not None and 0 <= py < h and 0 <= px < w:
            grid[py][px] = col

    for leg in legs:
        hx = leg.hip_world_x
        fx = leg.foot_world_x
        fy = leg.foot_world_y
        outward = -1 if leg.side == "left" else 1

        if leg.grounded:
            # Guaranteed 8-connected 3-row stance leg: hip (hx,19) -> knee (kx,20) -> tibia (mx,21) -> sand foot (fx,22)
            dx = fx - hx
            if dx == 0:
                kx = hx + outward
                mx = hx
            elif dx > 0:
                kx = hx + 1
                mx = min(fx, kx + 1)
            else:
                kx = hx - 1
                mx = max(fx, kx - 1)

            _put(kx, 20, col_hi)
            _put(mx, 21, col_lo)
            if abs(fx - mx) > 1:
                _put(mx + (1 if fx > mx else -1), 21, col_lo)
            _put(fx, GROUND_Y, col_lo)
        else:
            # Guaranteed 8-connected lifted swing leg: ground row y=22 stays 100% untouched sand!
            dx = fx - hx
            if fy <= 20:
                # Peak mid-swing lift: bent knee + tucked tip at row 20 (2 full px above sand!)
                kx = hx + (1 if dx > 0 else (-1 if dx < 0 else outward))
                _put(hx, 20, col_hi)
                _put(kx, 20, col_lo)
            else:
                # Lift / forward reach: femur at (kx, 20) 8-connected to hovering foot at (fx, 21)
                if dx > 0:
                    kx = hx + 1
                elif dx < 0:
                    kx = hx - 1
                else:
                    kx = hx
                _put(kx, 20, col_hi)
                _put(fx, 21, col_lo)


def _overlay_sprite(
    grid: PixelGrid,
    sprite_rows: List[str],
    x_left: int,
    y_top: int,
    max_rows: Optional[int] = None,
) -> None:
    """Blit non-transparent sprite pixels onto a 66x24 background grid."""
    h = len(grid)
    w = len(grid[0]) if h else 0
    rows = sprite_rows if max_rows is None else sprite_rows[:max_rows]
    for sy, row in enumerate(rows):
        py = y_top + sy
        if py < 0 or py >= h:
            continue
        for sx, ch in enumerate(row):
            if ch == ".":
                continue
            px = x_left + sx
            if 0 <= px < w:
                col = PALETTE.get(ch)
                if col is not None:
                    grid[py][px] = col


# ---------------------------------------------------------------------------
# Half-block ANSI / 256-color / plain-text rasterizer
# ---------------------------------------------------------------------------

def _rgb_to_ansi256(rgb: RGB) -> int:
    r, g, b = rgb
    return 16 + (36 * round(r / 255 * 5)) + (6 * round(g / 255 * 5)) + round(b / 255 * 5)


def _color_mode() -> str:
    if os.environ.get("NO_COLOR") or os.environ.get("TERM") == "dumb":
        return "none"
    ct = (os.environ.get("COLORTERM") or "").lower()
    term = (os.environ.get("TERM") or "").lower()
    if "truecolor" in ct or "24bit" in ct or "kitty" in term or "xterm" in term or "screen" in term or "tmux" in term or "linux" not in term:
        return "truecolor"
    return "256"


def _fg_seq(rgb: Optional[RGB], mode: str) -> str:
    if rgb is None:
        return "\x1b[39m"
    if mode == "256":
        return f"\x1b[38;5;{_rgb_to_ansi256(rgb)}m"
    return f"\x1b[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m"


def _bg_seq(rgb: Optional[RGB], mode: str) -> str:
    if rgb is None:
        return "\x1b[49m"
    if mode == "256":
        return f"\x1b[48;5;{_rgb_to_ansi256(rgb)}m"
    return f"\x1b[48;2;{rgb[0]};{rgb[1]};{rgb[2]}m"


def _crop_grid_width(grid: PixelGrid, max_cols: int) -> PixelGrid:
    """Center-crop horizontally if terminal is narrower than SCENE_W to prevent line-wrap."""
    if not grid:
        return grid
    cur_w = len(grid[0])
    if max_cols >= cur_w:
        return grid
    max_cols = max(24, max_cols)
    trim_left = (cur_w - max_cols) // 2
    trim_right = trim_left + max_cols
    return [row[trim_left:trim_right] for row in grid]


def render_pixel_grid(
    grid: PixelGrid,
    color_mode: Optional[str] = None,
    clear_eol: bool = False,
) -> List[str]:
    """Convert an even-height PixelGrid into H/2 terminal lines using UTF-8 half-blocks."""
    mode = color_mode or _color_mode()
    rows_out: List[str] = []
    eol = "\x1b[0m\x1b[K" if clear_eol and mode != "none" else ("\x1b[0m" if mode != "none" else "")

    for y in range(0, len(grid), 2):
        top_row = grid[y]
        bot_row = grid[y + 1] if (y + 1) < len(grid) else [None] * len(top_row)

        if mode == "none":
            chars: List[str] = []
            for top, bot in zip(top_row, bot_row):
                if top is None and bot is None:
                    chars.append(" ")
                elif top is not None and bot is None:
                    chars.append("▀")
                elif top is None and bot is not None:
                    chars.append("▄")
                elif y >= 18:
                    chars.append("≈" if y == 18 else "░")
                else:
                    chars.append("█")
            rows_out.append("".join(chars).rstrip())
            continue

        parts: List[str] = []
        cur_fg: object = "__unset__"
        cur_bg: object = "__unset__"

        for top, bot in zip(top_row, bot_row):
            if top is None and bot is None:
                want_fg, want_bg, ch = None, None, " "
            elif top is not None and bot is None:
                want_fg, want_bg, ch = top, None, "▀"
            elif top is None and bot is not None:
                want_fg, want_bg, ch = bot, None, "▄"
            elif top == bot:
                want_fg, want_bg, ch = top, cur_bg if cur_bg != "__unset__" else None, "█"
            else:
                want_fg, want_bg, ch = top, bot, "▀"

            if ch == " ":
                if cur_bg is not None and cur_bg != "__unset__":
                    parts.append("\x1b[49m")
                    cur_bg = None
                parts.append(" ")
                continue

            if ch == "█":
                if want_fg != cur_fg:
                    parts.append(_fg_seq(want_fg, mode))  # type: ignore[arg-type]
                    cur_fg = want_fg
                parts.append("█")
                continue

            if want_fg != cur_fg:
                parts.append(_fg_seq(want_fg, mode))  # type: ignore[arg-type]
                cur_fg = want_fg
            if want_bg != cur_bg:
                parts.append(_bg_seq(want_bg, mode))  # type: ignore[arg-type]
                cur_bg = want_bg
            parts.append(ch)

        parts.append(eol)
        rows_out.append("".join(parts))

    return rows_out


def compose_scene_grid(
    mascot: str = "sebashian",
    crab_x: int = STAGE_END_X,
    pose: str = "idle",
    wave_phase: int = 0,
    show_mascot: bool = True,
    max_cols: Optional[int] = None,
    leg_states: Optional[Tuple[LegState, LegState, LegState, LegState]] = None,
    torso_y_top: int = TORSO_Y_TOP,
    blooper_legacy_sprite: bool = False,
) -> PixelGrid:
    """Compose background cove + stable upper torso + 4 articulated walking legs."""
    m_id = _normalize_mascot(mascot)
    grid = _build_background(wave_phase=wave_phase)
    if show_mascot:
        if blooper_legacy_sprite and m_id == "sebashian":
            # Authentic v0.6.6 heritage blooper: full 13-row sprite w/ 5-leg windshield wiper & 1px vertical jitter
            legacy_sprite = BLOOPER_SEBASHIAN_SPRITES.get(pose, BLOOPER_SEBASHIAN_SPRITES["idle"])
            _overlay_sprite(grid, legacy_sprite, x_left=crab_x, y_top=torso_y_top)
        else:
            mascot_sprites = SPRITES.get(m_id, SPRITES["sebashian"])
            sprite = mascot_sprites.get(pose, mascot_sprites["idle"])
            if leg_states is not None:
                # Blit stable upper torso (rows 0..9) at constant TORSO_Y_TOP, then world-space legs
                _overlay_sprite(grid, sprite, x_left=crab_x, y_top=torso_y_top, max_rows=10)
                _draw_kinematic_legs(grid, m_id, leg_states)
            else:
                _overlay_sprite(grid, sprite, x_left=crab_x, y_top=torso_y_top)
    if max_cols is not None:
        grid = _crop_grid_width(grid, max_cols)
    return grid


def _normalize_mascot(mascot: str) -> str:
    key = (mascot or "sebashian").strip().lower()
    key = MASCOT_ALIASES.get(key, key)
    return key if key in MASCOT_ENTRANCES else "sebashian"


def render_static_scene(
    mascot: str = "sebashian",
    show_mascot: bool = True,
    max_cols: Optional[int] = None,
) -> str:
    """Render static pixel-art nautical scene for non-animated fallback & testing."""
    grid = compose_scene_grid(
        mascot=mascot,
        crab_x=STAGE_END_X,
        pose="idle",
        wave_phase=0,
        show_mascot=show_mascot,
        max_cols=max_cols,
        leg_states=_compute_settled_legs(STAGE_END_X),
    )
    lines = render_pixel_grid(grid, clear_eol=False)
    return "\n".join(lines) + "\n"


def get_greeting(mascot: str = "sebashian", rare: bool = False) -> str:
    """Return a mascot-specific greeting string without performing I/O."""
    m = MASCOT_ENTRANCES[_normalize_mascot(mascot)]
    if rare:
        return m["rare"]
    return random.choice(m["greetings"])


def _clip_text(text: str, max_len: int) -> str:
    if max_len < 8:
        return text[: max(1, max_len)]
    if len(text) <= max_len:
        return text
    return text[: max_len - 1] + "…"


def _format_greeting_footer(
    mascot: str,
    greeting: str,
    color_mode: str,
    show_hint: bool = False,
    show_greeting: bool = True,
    max_cols: int = 79,
) -> List[str]:
    """Format the 2 non-wrapping text lines beneath the 12-row pixel-art cove.

    During `walk`, `planted`, and `sip` stages, `show_greeting=False` keeps line 2
    quiet until all 4 feet are planted and the coffee sip completes!
    """
    m_id = _normalize_mascot(mascot)
    m = MASCOT_ENTRANCES[m_id]
    safe_cols = max(28, max_cols)

    if color_mode == "none":
        l1 = _clip_text(f"  ./softshell · {m['name']} — Hard commands. Soft landing.", safe_cols)
        l2 = _clip_text(f"  \"{greeting}\"", safe_cols) if show_greeting else ""
        return [l1, l2]

    eol = "\x1b[0m\x1b[K"
    brand = f"{CORAL_ANSI}{BOLD}./{RESET}{BOLD}softshell{RESET}"
    speaker = f"{m['color']}{BOLD}{m['name']}{RESET}"

    if show_hint and safe_cols >= 62:
        hint = _clip_text("any key to skip · SOFTSHELL_NO_ENTRANCE=1", safe_cols - 28)
        line1 = f"  {brand} {DIM}·{RESET} {speaker}  {DIM}({hint}){RESET}{eol}"
    else:
        tag = _clip_text("Hard commands. Soft landing.", max(8, safe_cols - 28))
        line1 = f"  {brand} {DIM}·{RESET} {speaker} {DIM}— {tag}{RESET}{eol}"

    if show_greeting:
        clipped_quote = _clip_text(f"\"{greeting}\"", safe_cols - 3)
        line2 = f"  {m['color']}{clipped_quote}{RESET}{eol}"
    else:
        line2 = f"{eol}"
    return [line1, line2]


# ---------------------------------------------------------------------------
# Gating & real-TTY in-place animation engine
# ---------------------------------------------------------------------------

def _is_interactive_shell() -> bool:
    """True only when connected to a real interactive terminal."""
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return False
    term = os.environ.get("TERM") or ""
    if not term or term == "dumb":
        return False
    if os.environ.get("CI"):
        return False
    return True


def _should_show_entrance() -> bool:
    """Fast config & environment gate (<1ms when non-interactive or disabled)."""
    if not _is_interactive_shell():
        return False
    if os.environ.get("SOFTSHELL_NO_ENTRANCE") in ("1", "true", "yes"):
        return False
    if os.environ.get("INTENTSHELL_NO_ENTRANCE") in ("1", "true", "yes"):
        return False
    try:
        cfg = load_config()
        if hasattr(cfg, "entrance") and not getattr(cfg.entrance, "enabled", False):
            return False
        if getattr(cfg, "quiet", False):
            return False
    except Exception:
        return False
    return True


def _write_unbuffered(fd: Optional[int], text: str) -> None:
    """Bypass Python TextIOWrapper buffering via direct os.write() when on a TTY fd."""
    if fd is not None:
        data = text.encode("utf-8", errors="replace")
        view = memoryview(data)
        total = len(data)
        sent = 0
        while sent < total:
            n = os.write(fd, view[sent:])
            if n <= 0:
                break
            sent += n
    else:
        sys.stdout.write(text)
        sys.stdout.flush()


def _clamp_duration(duration: Optional[float]) -> float:
    if duration is None:
        env_d = os.environ.get("SOFTSHELL_ENTRANCE_DURATION")
        if env_d:
            try:
                duration = float(env_d)
            except ValueError:
                duration = 1.5
        else:
            duration = 1.5
    return max(0.25, min(10.0, float(duration)))


def build_locomotion_frames(duration: float = 1.5, fps: int = 18) -> List[AnimationFrame]:
    """Build full kinematic frame timeline with constant gait frequency & 4-stage arrival:

      1. `walk`:    scuttles rightward at constant `WALK_SPEED_PX_S = STRIDE_PX * GAIT_HZ`
                    (gait frequency is strictly invariant across durations!).
      2. `planted`: arrives at `STAGE_END_X` with all 4 feet planted on sand (brief stop beat).
      3. `sip`:     all 4 feet remain planted while Sebashian takes a brief coffee sip.
      4. `greet`:   mug settles and the greeting appears below the cove.
    """
    dur = _clamp_duration(duration)
    fps = max(10, int(fps))
    dt = 1.0 / fps
    total_frames = max(8, int(round(dur * fps)))

    # Allocate fixed-feel arrival beats, scaling gracefully only for ultra-short <0.8s test runs
    if total_frames >= 22:
        planted_frames = 2
        sip_frames = 5
        min_greet_frames = 4
    elif total_frames >= 14:
        planted_frames = 2
        sip_frames = 3
        min_greet_frames = 3
    else:
        planted_frames = 1
        sip_frames = 1
        min_greet_frames = 2

    max_walk_frames_by_dist = int(round((MAX_WALK_DIST_PX / WALK_SPEED_PX_S) * fps))
    avail_walk_frames = max(4, total_frames - (planted_frames + sip_frames + min_greet_frames))
    walk_frames = min(max_walk_frames_by_dist, avail_walk_frames)
    greet_frames = max(1, total_frames - walk_frames - planted_frames - sip_frames)

    dx_per_frame = WALK_SPEED_PX_S * dt
    walk_dist = walk_frames * dx_per_frame
    start_x = float(STAGE_END_X) - walk_dist

    frames: List[AnimationFrame] = []
    settled_legs = _compute_settled_legs(STAGE_END_X)

    # Stage 1: Alternating planted-foot sideways walk (constant GAIT_HZ & constant speed!)
    for i in range(walk_frames):
        body_x = start_x + i * dx_per_frame
        crab_x = int(round(body_x))
        legs = _compute_walking_legs(start_x=start_x, body_x=body_x)
        # Pair A grounded -> walk_a steam curl; Pair B grounded -> walk_b steam curl
        pose = "walk_a" if legs[0].grounded else "walk_b"
        frames.append(
            AnimationFrame(
                frame_index=len(frames),
                time_s=len(frames) * dt,
                body_x=body_x,
                crab_x=crab_x,
                stage="walk",
                pose=pose,
                wave_phase=len(frames),
                show_greeting=False,
                legs=legs,
            )
        )

    # Stage 2: Stop at STAGE_END_X with all 4 feet planted on sand (pre-sip beat)
    for _ in range(planted_frames):
        idx = len(frames)
        frames.append(
            AnimationFrame(
                frame_index=idx,
                time_s=idx * dt,
                body_x=float(STAGE_END_X),
                crab_x=STAGE_END_X,
                stage="planted",
                pose="idle",
                wave_phase=idx,
                show_greeting=False,
                legs=settled_legs,
            )
        )

    # Stage 3: Brief coffee sip (all 4 feet remain planted on sand, greeting still held back)
    for _ in range(sip_frames):
        idx = len(frames)
        frames.append(
            AnimationFrame(
                frame_index=idx,
                time_s=idx * dt,
                body_x=float(STAGE_END_X),
                crab_x=STAGE_END_X,
                stage="sip",
                pose="sip",
                wave_phase=idx,
                show_greeting=False,
                legs=settled_legs,
            )
        )

    # Stage 4: Greeting revealed after feet planted & coffee sip completes!
    for _ in range(greet_frames):
        idx = len(frames)
        frames.append(
            AnimationFrame(
                frame_index=idx,
                time_s=idx * dt,
                body_x=float(STAGE_END_X),
                crab_x=STAGE_END_X,
                stage="greet",
                pose="idle",
                wave_phase=idx,
                show_greeting=True,
                legs=settled_legs,
            )
        )

    return frames


def build_animation_schedule(duration: float = 1.5, fps: int = 18) -> List[Tuple[int, str, int, bool]]:
    """Backwards-compatible schedule wrapper returning `[(crab_x, pose, wave_phase, show_greeting), ...]`."""
    return [
        (f.crab_x, f.pose, f.wave_phase, f.show_greeting)
        for f in build_locomotion_frames(duration=duration, fps=fps)
    ]


def build_blooper_frames(duration: float = 1.5, fps: int = 18) -> List[AnimationFrame]:
    """Build 'The Caffeinated Crustacean' blooper timeline preserving v0.6.6 (5f8c3c0) jitter:

      1. `walk`:    Sebashian vibrates into position (x=6 -> 23 ease-out) with the original
                    synchronized 5-leg windshield-wiper sprites + 1px vertical jitter
                    (`torso_y_top = 9` on `walk_b` vs `10` on `walk_a`).
      2. `planted`: brakes hard at STAGE_END_X with all 4 feet planted on sand.
      3. `sip`:     raises his espresso mug for a restorative sip.
      4. `greet`:   settles and delivers the caffeinated arrival line.
    """
    dur = _clamp_duration(duration)
    fps = max(10, int(fps))
    dt = 1.0 / fps
    total_frames = max(8, int(round(dur * fps)))

    if total_frames >= 22:
        planted_frames = 2
        sip_frames = 5
        greet_frames = 4
    elif total_frames >= 14:
        planted_frames = 2
        sip_frames = 3
        greet_frames = 3
    else:
        planted_frames = 1
        sip_frames = 1
        greet_frames = 2

    walk_frames = max(4, total_frames - (planted_frames + sip_frames + greet_frames))
    greet_frames = max(1, total_frames - walk_frames - planted_frames - sip_frames)

    start_x, end_x = 6, STAGE_END_X
    settled_legs = _compute_settled_legs(STAGE_END_X)
    frames: List[AnimationFrame] = []

    for i in range(walk_frames):
        u = i / max(1, walk_frames - 1)
        eased = 1.0 - ((1.0 - u) ** 1.65)
        body_x = start_x + (end_x - start_x) * eased
        crab_x = int(round(body_x))
        # High-frequency alternating walk_a / walk_b + 1px vertical torso bounce from 5f8c3c0!
        pose = "walk_a" if (i % 2 == 0) else "walk_b"
        y_top = TORSO_Y_TOP if pose != "walk_b" else (TORSO_Y_TOP - 1)
        frames.append(
            AnimationFrame(
                frame_index=len(frames),
                time_s=len(frames) * dt,
                body_x=body_x,
                crab_x=crab_x,
                stage="walk",
                pose=pose,
                wave_phase=len(frames),
                show_greeting=False,
                legs=settled_legs,
                torso_y_top=y_top,
                blooper_legacy_sprite=True,
            )
        )

    for _ in range(planted_frames):
        idx = len(frames)
        frames.append(
            AnimationFrame(
                frame_index=idx,
                time_s=idx * dt,
                body_x=float(STAGE_END_X),
                crab_x=STAGE_END_X,
                stage="planted",
                pose="idle",
                wave_phase=idx,
                show_greeting=False,
                legs=settled_legs,
                torso_y_top=TORSO_Y_TOP,
                blooper_legacy_sprite=False,
            )
        )

    for _ in range(sip_frames):
        idx = len(frames)
        frames.append(
            AnimationFrame(
                frame_index=idx,
                time_s=idx * dt,
                body_x=float(STAGE_END_X),
                crab_x=STAGE_END_X,
                stage="sip",
                pose="sip",
                wave_phase=idx,
                show_greeting=False,
                legs=settled_legs,
                torso_y_top=TORSO_Y_TOP,
                blooper_legacy_sprite=False,
            )
        )

    for _ in range(greet_frames):
        idx = len(frames)
        frames.append(
            AnimationFrame(
                frame_index=idx,
                time_s=idx * dt,
                body_x=float(STAGE_END_X),
                crab_x=STAGE_END_X,
                stage="greet",
                pose="idle",
                wave_phase=idx,
                show_greeting=True,
                legs=settled_legs,
                torso_y_top=TORSO_Y_TOP,
                blooper_legacy_sprite=False,
            )
        )

    return frames


def _is_reduced_motion(cfg=None) -> bool:
    for env_key in ("SOFTSHELL_REDUCED_MOTION", "REDUCED_MOTION", "NO_MOTION"):
        if os.environ.get(env_key, "").strip().lower() in ("1", "true", "yes", "on"):
            return True
    if cfg is not None and hasattr(cfg, "companion") and getattr(cfg.companion, "reduced_motion", False):
        return True
    return False


def should_trigger_blooper(
    mascot: str,
    animated: bool,
    cfg=None,
    *,
    rng: Optional[random.Random] = None,
    force_blooper: bool = False,
    is_preview: bool = False,
) -> bool:
    """Determine whether 'The Caffeinated Crustacean' blooper should play.

    Normal entrances always remain the corrected 4-leg locomotion unless either:
      - `force_blooper=True` (deterministic `--blooper` preview/dev trigger), OR
      - An eligible real (non-preview) animated Sebashian launch rolls `< 0.001` (0.1%).
    Respects animation enablement, reduced motion, and personality intensity.
    """
    m_id = _normalize_mascot(mascot)
    if not animated or _is_reduced_motion(cfg):
        return False
    if m_id != "sebashian":
        return False

    if force_blooper:
        return True

    # Preview runs never randomly mutate into the blooper unless `--blooper` was explicitly requested
    if is_preview:
        return False

    if cfg is not None:
        if hasattr(cfg, "entrance") and not getattr(cfg.entrance, "blooper_enabled", True):
            return False
        if hasattr(cfg, "personality"):
            if not getattr(cfg.personality, "enabled", True):
                return False
            intensity = getattr(cfg.personality, "intensity", "crabby")
            if intensity not in ("crabby", "extra_salty", "unhinged_crustacean"):
                return False

    prob = DEFAULT_BLOOPER_PROBABILITY
    if cfg is not None and hasattr(cfg, "entrance"):
        prob = float(getattr(cfg.entrance, "blooper_probability", DEFAULT_BLOOPER_PROBABILITY))
    prob = max(0.0, min(1.0, prob))
    if prob <= 0.0:
        return False
    chooser = rng if rng is not None else random
    return chooser.random() < prob


def _select_entrance_greeting(m_id: str, cfg=None, *, is_blooper: bool = False) -> str:
    """Select an intensity- and consent-respecting greeting line."""
    pers_enabled = True
    intensity = "crabby"
    if cfg is not None and hasattr(cfg, "personality"):
        pers_enabled = bool(getattr(cfg.personality, "enabled", True))
        intensity = str(getattr(cfg.personality, "intensity", "crabby") or "crabby")

    if not pers_enabled:
        return ""

    if is_blooper:
        if intensity == "sweet_supportive":
            return BLOOPER_SUPPORTIVE_LINE
        if intensity == "professional":
            return BLOOPER_PROFESSIONAL_LINE
        return BLOOPER_DEFAULT_LINE

    if intensity in ("sweet_supportive", "professional") and cfg is not None:
        try:
            from .personality.engine import PersonalityEngine
            eng = PersonalityEngine(cfg, persist=False)
            orig_m = eng.cfg.personality.mascot
            eng.cfg.personality.mascot = m_id
            line = eng.greeting()
            eng.cfg.personality.mascot = orig_m
            if line:
                return line
        except Exception:
            pass

    m = MASCOT_ENTRANCES[m_id]
    is_rare = random.random() < 0.05
    return m["rare"] if is_rare else random.choice(m["greetings"])


def _format_blooper_header(
    color_mode: str,
    max_cols: int = 79,
    revealed_warnings: int = 3,
) -> List[str]:
    """Render 5 clearly-labeled fictional theatrical status lines (<70 cols each) above the blooper canvas.

    Every line carries an explicit `🎭` theatrical marker and fictional blooper banner
    so it fits standard 80-column terminals cleanly without truncation and can never
    be mistaken for an OS, shell, or ShellWatch error.
    """
    safe_cols = max(28, max_cols)
    if color_mode == "none":
        lines = [
            _clip_text(f"  🎭 FICTIONAL BLOOPER · {BLOOPER_EVENT_NAME}", safe_cols),
            _clip_text(f"  🎭 {BLOOPER_JRE_LORE}", safe_cols),
        ]
        for i, w in enumerate(BLOOPER_THEATRICAL_WARNINGS):
            lines.append(_clip_text(f"  🎭 {w}", safe_cols) if i < revealed_warnings else "")
        return lines

    eol = "\x1b[0m\x1b[K"
    b_txt = _clip_text(f"🎭 FICTIONAL BLOOPER · {BLOOPER_EVENT_NAME}", safe_cols - 2)
    j_txt = _clip_text(f"🎭 {BLOOPER_JRE_LORE}", safe_cols - 2)
    out = [
        f"  {CORAL_ANSI}{BOLD}{b_txt}{RESET}{eol}",
        f"  {MIST_ANSI}{DIM}{j_txt}{RESET}{eol}",
    ]
    for i, w in enumerate(BLOOPER_THEATRICAL_WARNINGS):
        if i < revealed_warnings:
            w_txt = _clip_text(f"🎭 {w}", safe_cols - 2)
            col = YELLOW_ANSI if w.startswith("[WARNING]") else BLUE_ANSI
            out.append(f"  {col}{w_txt}{RESET}{eol}")
        else:
            out.append(f"{eol}")
    return out


def entrance(
    mascot: Optional[str] = None,
    animated: Optional[bool] = None,
    skip_check: bool = False,
    duration: Optional[float] = None,
    show_mascot: Optional[bool] = None,
    blooper: Optional[bool] = None,
    is_preview: bool = False,
) -> None:
    """Render Scuttle in Style terminal entrance cleanly in place."""
    if not skip_check and not _should_show_entrance():
        return

    try:
        cfg = load_config()
    except Exception:
        cfg = None

    env_blooper = os.environ.get("SOFTSHELL_ENTRANCE_BLOOPER", "").strip().lower() in ("1", "true", "yes")
    force_blooper = bool(blooper) or env_blooper

    if mascot is None:
        if force_blooper:
            mascot = "sebashian"
        else:
            mascot = cfg.personality.mascot if cfg else "sebashian"
    if animated is None:
        animated = cfg.entrance.animated if (cfg and hasattr(cfg, "entrance")) else True
    if _is_reduced_motion(cfg):
        animated = False
    if show_mascot is None:
        show_mascot = cfg.entrance.show_mascot if (cfg and hasattr(cfg, "entrance")) else True
    if duration is None:
        cfg_dur = getattr(cfg.entrance, "duration", 1.5) if (cfg and hasattr(cfg, "entrance")) else 1.5
        duration = _clamp_duration(cfg_dur)
    else:
        duration = _clamp_duration(duration)

    m_id = _normalize_mascot(mascot)
    use_blooper = bool(show_mascot) and should_trigger_blooper(
        m_id,
        bool(animated),
        cfg,
        force_blooper=force_blooper,
        is_preview=is_preview,
    )
    greeting = _select_entrance_greeting(m_id, cfg, is_blooper=use_blooper)
    newly_unlocked_blooper = False
    if use_blooper:
        try:
            from .achievements import unlock_achievement
            newly_unlocked_blooper, _ = unlock_achievement(
                BLOOPER_ACHIEVEMENT_ID,
                persist=not is_preview,
                source="entrance_blooper",
            )
        except Exception:
            newly_unlocked_blooper = False
        if newly_unlocked_blooper and greeting:
            greeting = f"{greeting}  [🏆 {BLOOPER_ACHIEVEMENT_TITLE}]"

    color_mode = _color_mode()
    term_size = shutil.get_terminal_size((80, 24))
    term_cols = term_size.columns
    term_rows = term_size.lines
    max_cols = max(28, term_cols - 1)

    out_fd: Optional[int] = None
    out_is_tty = False
    try:
        if sys.stdout.isatty():
            sys.stdout.flush()
            out_fd = sys.stdout.fileno()
            out_is_tty = True
    except Exception:
        out_fd = None
        out_is_tty = False

    # Static fallback: --no-anim, reduced motion, [entrance] animated = false, dumb/NO_COLOR, or non-TTY pipe capture
    if not animated or not out_is_tty or color_mode == "none":
        static_grid = compose_scene_grid(
            mascot=m_id,
            crab_x=STAGE_END_X,
            pose="idle",
            wave_phase=0,
            show_mascot=show_mascot,
            max_cols=max_cols,
            leg_states=_compute_settled_legs(STAGE_END_X),
        )
        header_lines = _format_blooper_header(color_mode=color_mode, max_cols=max_cols, revealed_warnings=3) if (force_blooper and m_id == "sebashian" and show_mascot) else []
        static_greeting = _select_entrance_greeting(m_id, cfg, is_blooper=bool(force_blooper and m_id == "sebashian"))
        scene_lines = render_pixel_grid(static_grid, color_mode=color_mode, clear_eol=False)
        footer_lines = _format_greeting_footer(
            m_id,
            static_greeting,
            color_mode=color_mode,
            show_hint=False,
            show_greeting=bool(static_greeting),
            max_cols=max_cols,
        )
        payload = "\n".join(header_lines + scene_lines + footer_lines) + "\n"
        _write_unbuffered(out_fd, payload)
        return

    # Interactive in-place animation on real TTY
    fps = 18
    frames = build_blooper_frames(duration=duration, fps=fps) if use_blooper else build_locomotion_frames(duration=duration, fps=fps)
    frame_dt = duration / max(1, len(frames))
    show_header_block = bool(use_blooper and term_rows >= 21)
    header_rows = 5 if show_header_block else 0
    canvas_rows = (SCENE_H // 2) + 2 + header_rows

    in_fd: Optional[int] = None
    owned_tty_fd: Optional[int] = None
    saved_termios = None
    try:
        import termios
        import tty
        if sys.stdin.isatty():
            in_fd = sys.stdin.fileno()
        else:
            try:
                owned_tty_fd = os.open("/dev/tty", os.O_RDONLY | os.O_NONBLOCK)
                in_fd = owned_tty_fd
            except OSError:
                in_fd = None
        if in_fd is not None:
            saved_termios = termios.tcgetattr(in_fd)
            tty.setcbreak(in_fd, termios.TCSANOW)
    except Exception:
        in_fd = None
        saved_termios = None

    interrupted_sigint = False
    prev_sigint = signal.getsignal(signal.SIGINT)

    def _on_sigint(signum, frame):
        nonlocal interrupted_sigint
        interrupted_sigint = True

    try:
        signal.signal(signal.SIGINT, _on_sigint)
    except Exception:
        pass

    reserved = False
    try:
        reserve_seq = "\x1b[?25l" + ("\n" * canvas_rows) + f"\x1b[{canvas_rows}A\r"
        _write_unbuffered(out_fd, reserve_seq)
        reserved = True

        t0 = time.monotonic()
        skipped = False

        for idx, frame in enumerate(frames):
            if interrupted_sigint or skipped:
                break

            grid = compose_scene_grid(
                mascot=m_id,
                crab_x=frame.crab_x,
                pose=frame.pose,
                wave_phase=frame.wave_phase,
                show_mascot=show_mascot,
                max_cols=max_cols,
                leg_states=frame.legs,
                torso_y_top=frame.torso_y_top,
                blooper_legacy_sprite=frame.blooper_legacy_sprite,
            )
            px_lines = render_pixel_grid(grid, color_mode=color_mode, clear_eol=True)
            is_last = idx == (len(frames) - 1)
            hdr_lines: List[str] = []
            if show_header_block:
                revealed = min(3, 1 + int((idx / max(1, len(frames) - 1)) * 3))
                if frame.stage in ("planted", "sip", "greet"):
                    revealed = 3
                hdr_lines = _format_blooper_header(
                    color_mode=color_mode,
                    max_cols=max_cols,
                    revealed_warnings=revealed,
                )
            footer = _format_greeting_footer(
                m_id,
                greeting,
                color_mode=color_mode,
                show_hint=not is_last,
                show_greeting=bool(frame.show_greeting and greeting),
                max_cols=max_cols,
            )

            move_top = f"\x1b[{canvas_rows}A\r" if idx > 0 else "\r"
            frame_str = (
                "\x1b[?2026h"
                + move_top
                + "\n".join(hdr_lines + px_lines + footer)
                + "\n"
                + "\x1b[?2026l"
            )
            _write_unbuffered(out_fd, frame_str)

            if is_last:
                break

            deadline = t0 + (idx + 1) * frame_dt
            while not interrupted_sigint:
                rem = deadline - time.monotonic()
                if rem <= 0:
                    break
                if in_fd is not None:
                    try:
                        rlist, _, _ = select.select([in_fd], [], [], rem)
                        if rlist:
                            try:
                                ch = os.read(in_fd, 32)
                                if b"\x03" in ch:
                                    interrupted_sigint = True
                            except OSError:
                                pass
                            skipped = True
                            break
                    except InterruptedError:
                        break
                    except Exception:
                        time.sleep(min(rem, 0.02))
                else:
                    time.sleep(rem)
                    break

        # If user pressed a skip key mid-animation (not Ctrl+C), snap cleanly to final planted + greeting frame
        if skipped and not interrupted_sigint and reserved:
            final_grid = compose_scene_grid(
                mascot=m_id,
                crab_x=STAGE_END_X,
                pose="idle",
                wave_phase=0,
                show_mascot=show_mascot,
                max_cols=max_cols,
                leg_states=_compute_settled_legs(STAGE_END_X),
            )
            hdr_lines = (
                _format_blooper_header(color_mode=color_mode, max_cols=max_cols, revealed_warnings=3)
                if show_header_block
                else []
            )
            px_lines = render_pixel_grid(final_grid, color_mode=color_mode, clear_eol=True)
            footer = _format_greeting_footer(
                m_id,
                greeting,
                color_mode=color_mode,
                show_hint=False,
                show_greeting=bool(greeting),
                max_cols=max_cols,
            )
            snap_str = (
                "\x1b[?2026h"
                + f"\x1b[{canvas_rows}A\r"
                + "\n".join(hdr_lines + px_lines + footer)
                + "\n"
                + "\x1b[?2026l"
            )
            _write_unbuffered(out_fd, snap_str)

    except KeyboardInterrupt:
        interrupted_sigint = True
    except Exception:
        pass
    finally:
        if saved_termios is not None and in_fd is not None:
            try:
                import termios
                termios.tcsetattr(in_fd, termios.TCSADRAIN, saved_termios)
            except Exception:
                pass
        if owned_tty_fd is not None:
            try:
                os.close(owned_tty_fd)
            except OSError:
                pass
        try:
            signal.signal(signal.SIGINT, prev_sigint)
        except Exception:
            pass
        try:
            cleanup = "\x1b[?2026l\x1b[0m\x1b[?25h"
            if interrupted_sigint and reserved:
                cleanup += "\r\x1b[K"
            _write_unbuffered(out_fd, cleanup)
        except Exception:
            pass


def main(argv: Optional[List[str]] = None) -> None:
    import argparse

    valid_mascots = list(MASCOTS) + [k for k in MASCOT_ALIASES if k not in MASCOTS]
    ap = argparse.ArgumentParser(
        description="SoftShell — Scuttle in Style terminal entrance (ANSI pixel art)"
    )
    ap.add_argument(
        "--mascot",
        default=None,
        choices=valid_mascots,
        help="Mascot to display (sebashian, crabigail, shellvis, clawrence, shelly; default: configured mascot)",
    )
    ap.add_argument(
        "--duration",
        type=float,
        default=None,
        help="Animation duration in seconds (default: configured or 1.5s preview)",
    )
    ap.add_argument(
        "--preview",
        action="store_true",
        help="Preview animation (~1.5s) immediately regardless of entrance.enabled setting",
    )
    ap.add_argument(
        "--no-anim",
        "--static",
        dest="no_anim",
        action="store_true",
        help="Render static pixel-art scene immediately without animation",
    )
    ap.add_argument(
        "--no-mascot",
        action="store_true",
        help="Render coastal palm scene without mascot sprite",
    )
    ap.add_argument(
        "--force",
        action="store_true",
        help="Bypass interactive/config checks",
    )
    ap.add_argument(
        "--blooper",
        "--caffeinated",
        dest="blooper",
        action="store_true",
        help="Trigger 'The Caffeinated Crustacean' blooper entrance (Sebashian v0.6.6 jitter)",
    )
    args = ap.parse_args(argv)

    dur = args.duration
    if dur is None and (args.preview or args.blooper):
        dur = 1.5

    entrance(
        mascot=args.mascot,
        animated=False if args.no_anim else (True if (args.preview or args.blooper) else None),
        skip_check=bool(args.force or args.preview or args.blooper),
        duration=dur,
        show_mascot=False if args.no_mascot else None,
        blooper=bool(args.blooper),
        is_preview=bool(args.preview),
    )


if __name__ == "__main__":
    main()
