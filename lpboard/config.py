"""Configuration: built-in defaults, overridden by a TOML file."""
import copy
import logging
import tomllib
from pathlib import Path

from .colors import CLAUDE_ORANGE

log = logging.getLogger(__name__)

STATE_DIR = Path.home() / ".lpboard"

DEFAULTS = {
    "device": {
        "port": "",          # substring of the MIDI port name; blank = auto-detect
        "brightness": 0.8,   # 0..1 overall
        "fps": 30,
    },
    "server": {"host": "127.0.0.1", "port": 8765},
    "takeover": {"seconds": 2.0, "extend_seconds": 0.2},
    "counter": {"columns": [1, 3]},  # which 2 columns of the 4x4 quadrant hold tens / ones
    "manage": {
        "pinned": ["claude"],
        "snooze_minutes": 30,
        "hold_dismiss_seconds": 0.6,
        "hold_clear_seconds": 2.0,
    },
    # Idle-page bottom-right quadrant: top-left, top-right, bottom-left, bottom-right.
    "launchers": [
        {"name": "github", "target": "https://github.com/", "color": "#e0e0e0"},
        {"name": "linkedin", "target": "https://www.linkedin.com/feed/", "color": "#0a66c2"},
        {"name": "spotify", "target": "spotify:", "color": "#1ed760"},
        {"name": "claude", "target": "https://claude.ai/", "color": CLAUDE_ORANGE},
    ],
    # Per-app look and what opening one of its notifications does.
    # icon: a built-in icon name or a path to a PNG (needs Pillow).
    "apps": {
        "claude": {"color": CLAUDE_ORANGE, "icon": "claude", "open": "https://claude.ai/"},
        "slack": {"color": "#e01e5a", "icon": "slack", "open": ""},
        "discord": {"color": "#5865f2", "icon": "discord", "open": ""},
        "gmail": {"color": "#ea4335", "icon": "gmail", "open": "https://mail.google.com/"},
        "calendar": {"color": "#4285f4", "icon": "calendar", "open": "https://calendar.google.com/"},
        "github": {"color": "#e0e0e0", "icon": "github", "open": "https://github.com/notifications"},
        "linkedin": {"color": "#0a66c2", "icon": "linkedin", "open": "https://www.linkedin.com/notifications/"},
        "spotify": {"color": "#1ed760", "icon": "spotify", "open": "spotify:"},
        "teams": {"color": "#6264a7", "icon": "teams", "open": ""},
    },
    # Map raw app names (e.g. from Linux notifications) to the names above.
    "aliases": {"microsoft teams": "teams", "google calendar": "calendar", "thunderbird": "gmail"},
    "sources": {"linux_dbus": True, "ignore_apps": []},
}


def _merge(base, override):
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v)
        else:
            base[k] = v
    return base


def find_config(explicit=None):
    if explicit:
        return Path(explicit)
    for p in (Path.cwd() / "config.toml", STATE_DIR / "config.toml"):
        if p.exists():
            return p
    return None


def load(explicit=None) -> dict:
    cfg = copy.deepcopy(DEFAULTS)
    path = find_config(explicit)
    if path:
        # utf-8-sig: tolerate the BOM that Windows editors / PowerShell like to add.
        _merge(cfg, tomllib.loads(path.read_text(encoding="utf-8-sig")))
        log.info("Loaded config from %s", path)
    return cfg

