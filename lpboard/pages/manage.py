"""Notification management page (down arrow)."""
from .. import icons
from ..colors import AMBER, BLUE, OFF, RED, WHITE, pulse, scale
from .common import Page, block_index, draw_icon, draw_scroll_text, quad_blocks

APP_SLOTS = 5  # right column rows 1-5; rows 6/7/8 scroll up / down / to top
ACTION_BLOCKS = quad_blocks(5, 5)
ACT_OPEN, ACT_SNOOZE, ACT_READ, ACT_CLEAR = range(4)


def list_pad(j):
    """Position of the j-th notification in the bottom-left quadrant."""
    return (5 + j // 4, 1 + j % 4)


def list_index(rc):
    r, c = rc
    return (r - 5) * 4 + (c - 1) if r >= 5 and 1 <= c <= 4 else None


class ManagePage(Page):
    def __init__(self, cfg, store, styles, open_target):
        self.m = cfg["manage"]
        self.store = store
        self.styles = styles
        self.open_target = open_target
        self.selected = None
        self.offset = 0

    # ---- state -----------------------------------------------------------
    def _apps(self):
        """Apps with notifications; keeps the selection and scroll offset valid."""
        apps = self.store.apps_sorted(self.m["pinned"])
        if self.selected not in apps:
            self.selected = apps[0] if apps else None
        self.offset = max(0, min(self.offset, len(apps) - APP_SLOTS))
        return apps

    # ---- input -----------------------------------------------------------
    def on_release(self, rc, duration):
        apps = self._apps()
        r, c = rc
        if c == 9:
            self._app_column(r, apps)
            return
        if not self.selected:
            return
        j = list_index(rc)
        if j is not None:
            self._notification_pad(j, duration)
            return
        act = block_index(ACTION_BLOCKS, rc)
        if act == ACT_OPEN:
            self.open_target(self.styles.open_target(self.selected))
        elif act == ACT_SNOOZE:
            self.store.toggle_snooze(self.selected, float(self.m["snooze_minutes"]) * 60)
        elif act == ACT_READ:
            self.store.mark_all_read(self.selected)

    def _app_column(self, r, apps):
        if 1 <= r <= APP_SLOTS and self.offset + r - 1 < len(apps):
            self.selected = apps[self.offset + r - 1]
        elif r == 6:
            self.offset = max(0, self.offset - 1)
        elif r == 7 and self.offset + APP_SLOTS < len(apps):
            self.offset += 1
        elif r == 8:
            self.offset = 0
            self.selected = apps[0] if apps else None

    def _notification_pad(self, j, duration):
        items = self.store.items_for(self.selected)
        if j >= len(items):
            return
        n = items[j]
        if duration >= float(self.m["hold_dismiss_seconds"]):
            self.store.dismiss(n.id)
        else:
            self.store.mark_read(n.id)
            self.open_target(n.url or self.styles.open_target(n.app))

    def tick(self, now, held, fired):
        if not self.selected:
            return
        hold = float(self.m["hold_clear_seconds"])
        for rc, t0 in held.items():
            if rc not in fired and now - t0 >= hold and block_index(ACTION_BLOCKS, rc) == ACT_CLEAR:
                self.store.clear_app(self.selected)
                fired.add(rc)

    # ---- drawing ---------------------------------------------------------
    def render(self, f, now, held):
        apps = self._apps()
        self._app_column_leds(f, now, apps)
        if not self.selected:
            draw_icon(f, icons.ICONS["check"], 1, 1)
            return
        app = self.selected
        draw_scroll_text(f, self.styles.label(app), 1, 1, 8, now)  # top half
        self._notifications(f, now, held, app)
        self._actions(f, now, held, app)

    def _app_column_leds(self, f, now, apps):
        for slot, app in enumerate(apps[self.offset:self.offset + APP_SLOTS]):
            sel = app == self.selected
            if self.store.is_snoozed(app):
                k = 0.08
            elif self.store.needs_reply(app):
                k = pulse(now, 1.0, 0.3, 1.0) if sel else pulse(now, 1.0, 0.06, 0.35)
            else:
                k = 1.0 if sel else 0.25
            f[(slot + 1, 9)] = scale(self.styles.colour(app), k)
        f[(6, 9)] = scale(WHITE, 0.6) if self.offset > 0 else OFF
        f[(7, 9)] = scale(WHITE, 0.6) if self.offset + APP_SLOTS < len(apps) else OFF
        f[(8, 9)] = scale(WHITE, 0.25 if self.offset > 0 else 0.05)

    def _notifications(self, f, now, held, app):
        colour = self.styles.colour(app)
        hold = float(self.m["hold_dismiss_seconds"])
        for j, n in enumerate(self.store.items_for(app)[:16]):
            rc = list_pad(j)
            if rc in held and now - held[rc] >= hold:
                f[rc] = RED  # release now to dismiss
            elif n.read:
                f[rc] = scale(colour, 0.1)
            elif n.needs_reply:
                f[rc] = scale(colour, pulse(now, 1.0, 0.15, 1.0))
            else:
                f[rc] = scale(colour, 0.6)

    def _actions(self, f, now, held, app):
        snoozed = self.store.is_snoozed(app)
        looks = {
            ACT_OPEN: scale(self.styles.colour(app), 0.6),
            ACT_SNOOZE: scale(AMBER, pulse(now, 0.5, 0.2, 0.8) if snoozed else 0.4),
            ACT_READ: scale(BLUE, 0.45),
            ACT_CLEAR: scale(RED, 0.3),
        }
        clear_hold = float(self.m["hold_clear_seconds"])
        for act, blk in enumerate(ACTION_BLOCKS):
            for rc in blk:
                c = looks[act]
                if rc in held:
                    if act == ACT_CLEAR:  # fills up as the hold completes
                        c = scale(RED, 0.3 + 0.7 * min((now - held[rc]) / clear_hold, 1.0))
                    else:
                        c = WHITE
                f[rc] = c
