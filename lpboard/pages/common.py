"""Building blocks shared by every page: app styling, drawing helpers, the Page interface."""
from .. import font, grid, icons
from ..colors import WHITE, colour_for_name, hex_rgb, scale

SCROLL_FG = (150.0, 0.0, 30.0)  # burgundy letters
SCROLL_BG = scale(WHITE, 0.35)  # on a white background


class Frame(dict):
    """{(row, col): (r, g, b)} for one tick. Pads in `instant` skip the easing/fade."""

    def __init__(self):
        super().__init__()
        self.instant = set()


def quad_blocks(top, left):
    """A 4x4 quadrant split into four 2x2 blocks, in order TL, TR, BL, BR."""
    return [grid.block(top + dy, left + dx, 2, 2) for dy in (0, 2) for dx in (0, 2)]


def block_index(blocks, rc):
    """Which block holds rc, or None."""
    return next((i for i, blk in enumerate(blocks) if rc in blk), None)


def draw_icon(f, icon, top, left):
    for y, row in enumerate(icon):
        for x, px in enumerate(row):
            f[(top + y, left + x)] = px


def draw_scroll_text(f, text, top, left, width, t, fg=SCROLL_FG, bg=SCROLL_BG):
    """Scroll `text` through a 4-row area `width` pads wide, `t` seconds in. Drawn
    without fading, so letters stay crisp instead of leaving a trail."""
    for x, col in enumerate(font.scroll_window(text, width, t)):
        for y, lit in enumerate(col):
            rc = (top + y, left + x)
            f[rc] = fg if lit else bg
            f.instant.add(rc)


class Ticker:
    """Queue of (text, item) pairs, each text scrolled through once and then dropped.
    A text already queued or showing isn't repeated; its item is updated to the newest."""

    def __init__(self, width):
        self.width = width
        self.queue = []  # [text, item] pairs
        self.showing = None  # [text, item]
        self.started = 0.0

    def push(self, text, item=None):
        for entry in ([self.showing] if self.showing else []) + self.queue:
            if entry[0] == text:
                entry[1] = item
                return
        self.queue.append([text, item])

    def current(self, now):
        """(text, seconds into its pass, item), or None when there's nothing to show."""
        if self.showing and now - self.started >= font.pass_seconds(self.showing[0], self.width):
            self.showing = None
        if self.showing is None and self.queue:
            self.showing, self.started = self.queue.pop(0), now
        if not self.showing:
            return None
        text, item = self.showing
        return text, now - self.started, item


class NotificationActions:
    """What pressing a notification does, shared by every page."""

    def __init__(self, store, styles, open_target, show_popup):
        self.store = store
        self.styles = styles
        self.open_target = open_target
        self.show_popup = show_popup  # show_popup(title, body): a desktop notification

    def replay(self, n):
        """Pop the notification up on the desktop again."""
        self.show_popup(n.title or self.styles.label(n.app), n.body)

    def open(self, n):
        """Open its link, else its app; if neither is known, replay it. Marks it read."""
        self.store.mark_read(n.id)
        if n.url or self.styles.open_target(n.app) or self.styles.app_uri(n.app):
            self.open_app(n.app, n.url)
        else:
            self.replay(n)

    def open_app(self, app, target=None):
        """Switch to the app's open window/tab, else launch its desktop app, else open
        `target` (default: the app's `open`)."""
        self.open_target(target or self.styles.open_target(app),
                         self.styles.find(app), self.styles.app_uri(app))


class AppStyles:
    """Colour, icon and open-target for an app, from config, with fallbacks."""

    def __init__(self, apps_cfg: dict):
        self.apps_cfg = apps_cfg
        self._icons = {}

    def cfg(self, app):
        return self.apps_cfg.get(app, {})

    def colour(self, app):
        c = self.cfg(app).get("color")
        return hex_rgb(c) if c else colour_for_name(app)

    def label(self, app):
        """Display name: config `label`, else the app name."""
        return self.cfg(app).get("label") or app

    def open_target(self, app):
        return self.cfg(app).get("open")

    def app_uri(self, app):
        """URI that launches the desktop app (e.g. 'discord:'), used when it's installed."""
        return self.cfg(app).get("app")

    def find(self, app):
        """Window/tab titles to switch to instead of opening anew: config `find`
        (a string or list), else the display name."""
        f = self.cfg(app).get("find") or self.label(app)
        return [f] if isinstance(f, str) else list(f)

    def icon(self, app):
        if app not in self._icons:
            spec = self.cfg(app).get("icon", "")
            icon = icons.ICONS.get(spec) or (icons.load_png(spec) if spec else None)
            self._icons[app] = icon or icons.tinted_bell(self.colour(app))
        return self._icons[app]


class Page:
    """A screen of the board. Pages draw into a frame dict and react to buttons;
    `held` maps currently held buttons to their press time."""

    def render(self, f, now, held):
        raise NotImplementedError

    def on_release(self, rc, duration):
        pass

    def on_notification(self, n, now):
        """A new notification arrived (not snoozed)."""

    def tick(self, now, held, fired):
        """Long-hold actions; add a button to `fired` once its hold action ran."""
