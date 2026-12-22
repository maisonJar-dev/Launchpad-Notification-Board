"""8x8 pixel-art icons and optional PNG loading."""
import logging

from .colors import CLAUDE_ORANGE, OFF, hex_rgb

log = logging.getLogger(__name__)

# '.' = off. Each icon has its own small palette.
_ART = {
    "gmail": ({"R": "#ea4335", "B": "#4285f4", "G": "#34a853", "W": "#9a9a9a"}, [
        "........",
        "RR....RR",
        "BRR..RRG",
        "BWRRRRWG",
        "BWWRRWWG",
        "BWWWWWWG",
        "BWWWWWWG",
        "........",
    ]),
    "slack": ({"C": "#36c5f0", "G": "#2eb67d", "Y": "#ecb22e", "R": "#e01e5a"}, [
        "..C..G..",
        "..C..G..",
        "YYCYYGYY",
        "..C..G..",
        "..C..G..",
        "RRCRRGRR",
        "..C..G..",
        "..C..G..",
    ]),
    "discord": ({"P": "#5865f2", "W": "#ffffff"}, [
        "........",
        ".PP..PP.",
        "PPPPPPPP",
        "PPWPPWPP",
        "PPWPPWPP",
        "PPPPPPPP",
        ".PP..PP.",
        "........",
    ]),
    "github": ({"W": "#d0d0d0"}, [
        ".W....W.",
        ".WW..WW.",
        ".WWWWWW.",
        "WW.WW.WW",
        "WWWWWWWW",
        ".WWWWWW.",
        "..W..W..",
        "..W..W..",
    ]),
    "linkedin": ({"B": "#0a66c2", "W": "#ffffff"}, [
        "BBBBBBBB",
        "BWBBBBBB",
        "BBBBBBBB",
        "BWBWWWBB",
        "BWBWBBWB",
        "BWBWBBWB",
        "BWBWBBWB",
        "BBBBBBBB",
    ]),
    "spotify": ({"G": "#1ed760"}, [
        "..GGGG..",
        ".GGGGGG.",
        "G.....GG",
        "GGGGGG.G",
        "GG....GG",
        "GGGGG.GG",
        ".G...GG.",
        "..GGGG..",
    ]),
    "claude": ({"O": CLAUDE_ORANGE}, [
        "O..O..O.",
        ".O.O.O..",
        "..OOO...",
        "OOOOOOO.",
        "..OOO...",
        ".O.O.O..",
        "O..O..O.",
        "........",
    ]),
    "calendar": ({"R": "#ea4335", "W": "#b0b0b0"}, [
        ".R....R.",
        "RRRRRRRR",
        "RRRRRRRR",
        "WWWWWWWW",
        "W.W.W.WW",
        "WWWWWWWW",
        "W.W.W.WW",
        "WWWWWWWW",
    ]),
    "teams": ({"P": "#6264a7", "W": "#ffffff"}, [
        "PPPPPPPP",
        "PWWWWWWP",
        "PPPWWPPP",
        "PPPWWPPP",
        "PPPWWPPP",
        "PPPWWPPP",
        "PPPWWPPP",
        "PPPPPPPP",
    ]),
    "check": ({"G": "#20c040"}, [
        "........",
        "........",
        ".......G",
        "......G.",
        "G....G..",
        ".G..G...",
        "..GG....",
        "........",
    ]),
    "bell": ({"Y": "#ffffff"}, [
        "...YY...",
        "..YYYY..",
        ".YYYYYY.",
        ".YYYYYY.",
        ".YYYYYY.",
        "YYYYYYYY",
        "........",
        "...YY...",
    ]),
}


def _build(name):
    palette, rows = _ART[name]
    pal = {k: hex_rgb(v) for k, v in palette.items()}
    return [[pal.get(ch, OFF) for ch in row] for row in rows]


ICONS = {name: _build(name) for name in _ART}


def tinted_bell(colour):
    return [[colour if px != OFF else OFF for px in row] for row in ICONS["bell"]]


def load_png(path):
    """Shrink a PNG to 8x8 RGB. Needs Pillow; returns None if unavailable."""
    try:
        from PIL import Image
    except ImportError:
        log.warning("Pillow not installed; can't load %s", path)
        return None
    try:
        img = Image.open(path).convert("RGBA").resize((8, 8), Image.LANCZOS)
    except OSError as e:
        log.warning("Couldn't load icon %s: %s", path, e)
        return None
    out = []
    for y in range(8):
        row = []
        for x in range(8):
            r, g, b, a = img.getpixel((x, y))
            k = a / 255.0
            row.append((r * k, g * k, b * k) if a > 40 else OFF)
        out.append(row)
    return out
