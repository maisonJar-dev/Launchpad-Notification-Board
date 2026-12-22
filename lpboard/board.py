"""The board: routes buttons to the active page, owns the top row and the
full-grid takeover shown when a notification arrives.

Coordinates are described in grid.py; page layouts in pages/idle.py and pages/manage.py.
"""
import time

from . import grid
from .colors import AMBER, WHITE, pulse, scale
from .pages import AppStyles, IdlePage, ManagePage
from .pages.common import Frame, NotificationActions, draw_icon
from .store import Notification, Store

PAGE_BUTTONS = {(0, 1): "idle", (0, 2): "manage"}  # up arrow, down arrow


class Takeover:
    """An app icon filling the grid for a few seconds after a notification."""

    def __init__(self, seconds: float, extend: float):
        self.seconds = seconds
        self.extend = extend
        self.app = None
        self.until = 0.0
        self.blink_until = 0.0

    def active(self, now):
        return self.app is not None and now < self.until

    def arrive(self, app, now):
        if self.active(now) and app == self.app:
            self.until += self.extend  # same app: blink and stay a little longer
            self.blink_until = now + 0.12
        else:
            self.app, self.until, self.blink_until = app, now + self.seconds, 0.0

    def cancel(self):
        self.app = None

    def blinking(self, now):
        return now < self.blink_until


class Board:
    def __init__(self, cfg: dict, store: Store, claude, open_target, show_popup):
        self.store = store
        self.styles = AppStyles(cfg["apps"])
        actions = NotificationActions(store, self.styles, open_target, show_popup)
        self.pages = {
            "idle": IdlePage(cfg, store, self.styles, actions, claude),
            "manage": ManagePage(cfg, store, self.styles, actions),
        }
        self.page = "idle"
        t = cfg["takeover"]
        self.takeover = Takeover(float(t["seconds"]), float(t["extend_seconds"]))
        self.held = {}    # (row, col) -> press time
        self.fired = set()  # held buttons whose press was already consumed

    @property
    def current(self):
        return self.pages[self.page]

    # ---- events ------------------------------------------------------------
    def on_arrival(self, n: Notification):
        if self.store.is_snoozed(n.app):
            return
        now = time.monotonic()
        self.takeover.arrive(n.app, now)
        for page in self.pages.values():
            page.on_notification(n, now)

    def press(self, rc, now):
        self.held[rc] = now
        if rc in PAGE_BUTTONS:
            self.page = PAGE_BUTTONS[rc]
            self.fired.add(rc)
        elif self.takeover.active(now) and rc in grid.GRID:
            self.takeover.cancel()  # tap the grid to skip; don't act on what's underneath
            self.fired.add(rc)

    def release(self, rc, now):
        t0 = self.held.pop(rc, None)
        if rc in self.fired:
            self.fired.discard(rc)
        elif t0 is not None:
            self.current.on_release(rc, now - t0)

    def tick(self, now):
        self.current.tick(now, self.held, self.fired)

    # ---- drawing -------------------------------------------------------------
    def render(self, now):
        """Returns a Frame; pads in frame.instant are drawn without easing."""
        f = Frame()
        self._top_row(f, now)
        if self.takeover.active(now):
            if not self.takeover.blinking(now):
                draw_icon(f, self.styles.icon(self.takeover.app), 1, 1)
            f.instant.update(grid.GRID)
        else:
            self.current.render(f, now, self.held)
        return f

    def _top_row(self, f, now):
        idle = self.page == "idle"
        f[(0, 1)] = scale(WHITE, 1.0 if idle else 0.12)
        if not idle:
            f[(0, 2)] = WHITE
        elif self.store.unread_count():
            reply = self.store.any_needs_reply()
            f[(0, 2)] = scale(AMBER, pulse(now, 1.0, 0.2, 1.0) if reply else 0.6)
        else:
            f[(0, 2)] = scale(WHITE, 0.12)
