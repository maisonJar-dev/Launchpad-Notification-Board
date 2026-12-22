"""Idle page (up arrow).

rows 1-4           off; a new notification's app name scrolls through once
rows 5-8, cols 1-4 unread counter (binary-coded decimal)
rows 5-8, cols 5-8 launchers (2x2 each)
"""
from ..colors import OFF, RED, WHITE, blink, hex_rgb, lerp, pulse, scale
from .common import Page, Ticker, block_index, draw_scroll_text, quad_blocks

TICKER_ROWS = 4  # rows 1-4
LAUNCHER_BLOCKS = quad_blocks(5, 5)

SPINNER_STEP = 0.35  # seconds per pad
# Head, then tail. The tail stays fairly bright: very dim orange reads as brown/red on the pads.
SPINNER_TRAIL = (1.0, 0.6, 0.45, 0.35)

DIGIT_COLOUR = (0.0, 200.0, 255.0)
SEPARATOR_LEVEL = 0.1


def spinner(blk, colour, now):
    """A 2x2 block (TL, TR, BL, BR) lit as a clockwise spinner: TL -> TR -> BR -> BL."""
    ring = [blk[0], blk[1], blk[3], blk[2]]
    head = int(now / SPINNER_STEP) % 4
    return {ring[(head - i) % 4]: scale(colour, k) for i, k in enumerate(SPINNER_TRAIL)}


def draw_counter(f, count, top, left, columns, now):
    """Binary-coded decimal in a 4x4 quadrant: a tens and a ones column,
    pads worth 1, 2, 4, 8 from the top down. Unlit slots glow faintly; the other two
    columns are dim white separators."""
    for col in range(1, 5):
        if col not in columns:
            for row in range(top, top + 4):
                f[(row, left + col - 1)] = scale(WHITE, SEPARATOR_LEVEL)
    tens, ones = divmod(min(count, 99), 10)
    warm = min(count / 30.0, 1.0) * 0.7
    lit_level = pulse(now, 2.0, 0.4, 1.0) if count > 99 else 1.0
    colour = lerp(DIGIT_COLOUR, RED, warm)
    for digit, col in ((tens, columns[0]), (ones, columns[1])):
        for bit in range(4):
            lit = digit >> bit & 1
            f[(top + bit, left + col - 1)] = scale(colour, lit_level if lit else 0.06)


class IdlePage(Page):
    def __init__(self, cfg, store, styles, actions, claude):
        self.counter_cols = cfg["counter"]["columns"]
        self.store = store
        self.styles = styles
        self.actions = actions  # NotificationActions
        self.claude = claude  # ClaudeActivity: is a session working?
        self.launchers = cfg["launchers"][:4]
        self.ticker = Ticker(width=8)
        self.scrolling = None  # notification whose name is scrolling right now

    def on_notification(self, n, now):
        self.ticker.push(self.styles.label(n.app), n)

    def on_release(self, rc, duration):
        if rc[0] <= TICKER_ROWS:
            if self.scrolling:  # tap while a name scrolls: open that notification
                self.actions.open(self.scrolling)
            return
        i = block_index(LAUNCHER_BLOCKS, rc)
        if i is not None and i < len(self.launchers):
            ln = self.launchers[i]
            self.store.mark_all_read(ln.get("name"))  # you're going to look: stop the badge/blink
            self.actions.open_app(ln.get("name"), ln.get("target"))

    def render(self, f, now, held):
        showing = self.ticker.current(now)
        self.scrolling = showing[2] if showing else None
        if showing:  # rows 1-4 stay off otherwise
            text, t, _ = showing
            draw_scroll_text(f, text, 1, 1, 8, t)
        draw_counter(f, self.store.unread_count(), 5, 1, self.counter_cols, now)
        self._launchers(f, now, held)

    def _launchers(self, f, now, held):
        for ln, blk in zip(self.launchers, LAUNCHER_BLOCKS):
            base = hex_rgb(ln.get("color", "#ffffff"))
            looks = dict.fromkeys(blk, scale(base, 0.55))
            name = ln.get("name")
            if name == "claude":
                looks = self._claude_status(blk, base, now) or looks
            elif self.store.unread_count(name):
                looks[blk[1]] = RED  # badge: top-right pad
            for rc in blk:
                f[rc] = WHITE if rc in held else looks[rc]

    def _claude_status(self, blk, base, now):
        """Red blink when Claude waits on you, a spinner while it's working, else None."""
        if self.store.needs_reply("claude"):
            return dict.fromkeys(blk, RED if blink(now, 1.5) else OFF)
        if self.claude.busy:
            return spinner(blk, base, now)
        return None
