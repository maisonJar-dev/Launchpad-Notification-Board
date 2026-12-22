import colorsys
import hashlib
import math

OFF = (0.0, 0.0, 0.0)
WHITE = (255.0, 255.0, 255.0)
RED = (255.0, 20.0, 0.0)
AMBER = (255.0, 150.0, 0.0)
BLUE = (40.0, 110.0, 255.0)
# Tuned for the pads: Claude's brand #d97757 has enough blue that the LEDs show it as pink.
CLAUDE_ORANGE = "#ff5a00"


def hex_rgb(value) -> tuple:
    if isinstance(value, (list, tuple)):
        return tuple(float(v) for v in value)
    s = str(value).lstrip("#")
    return (float(int(s[0:2], 16)), float(int(s[2:4], 16)), float(int(s[4:6], 16)))


def scale(c, k: float):
    k = max(0.0, k)
    return tuple(min(255.0, v * k) for v in c)


def lerp(a, b, t: float):
    t = max(0.0, min(1.0, t))
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def pulse(now: float, hz: float = 1.0, lo: float = 0.25, hi: float = 1.0) -> float:
    """Smooth 0..1 breathing envelope mapped to lo..hi."""
    s = 0.5 + 0.5 * math.sin(2 * math.pi * hz * now)
    return lo + (hi - lo) * s


def blink(now: float, hz: float = 1.0) -> bool:
    return (now * hz) % 1.0 < 0.5


def colour_for_name(name: str):
    """Stable, saturated colour for an app we have no colour for."""
    h = int(hashlib.md5(name.encode()).hexdigest()[:4], 16) / 0xFFFF
    r, g, b = colorsys.hsv_to_rgb(h, 0.85, 1.0)
    return (r * 255, g * 255, b * 255)
