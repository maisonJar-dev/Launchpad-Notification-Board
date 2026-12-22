"""Main loop: wires the device, notification sources, store and board together."""
import logging
import queue
import sys
import time

from . import server, toast
from .board import Board
from .colors import OFF, lerp, scale
from .config import STATE_DIR
from .device import Launchpad
from .opener import open_target
from .sources.claude import ClaudeActivity
from .store import Notification, Store

log = logging.getLogger(__name__)
EASE = 0.3  # per-frame approach towards the target colour


class Every:
    """Fires at most once per `seconds`."""

    def __init__(self, seconds):
        self.seconds = seconds
        self.next = 0.0

    def due(self, now):
        if now < self.next:
            return False
        self.next = now + self.seconds
        return True


def ease(shown: dict, target: dict, instant) -> dict:
    """Move each pad part-way towards its target colour; `instant` pads jump straight there."""
    return {
        rc: target.get(rc, OFF) if rc in instant else lerp(shown.get(rc, OFF), target.get(rc, OFF), EASE)
        for rc in set(shown) | set(target)
    }


class App:
    def __init__(self, cfg):
        self.cfg = cfg
        self.store = Store(STATE_DIR / "state.json")
        self.store.load()
        self.events = queue.Queue()
        self.claude = ClaudeActivity(self.store, lambda n: self.board.on_arrival(n))
        self.board = Board(cfg, self.store, self.claude, open_target, toast.show)
        self.lp = Launchpad(lambda r, c, down: self.submit("button", (r, c, down)), cfg["device"]["port"])
        self.brightness = float(cfg["device"]["brightness"])
        self.shown = {}

    def submit(self, kind, payload):
        """Thread-safe: everything that changes state goes through the main loop."""
        self.events.put((kind, payload))

    def app_name(self, raw) -> str:
        key = (raw or "unknown").strip().lower()
        return self.cfg["aliases"].get(key, key)

    def add(self, n: Notification):
        self.board.on_arrival(self.store.add(n))

    def notify(self, payload):
        """Shared rules for every source: aliases, ignored apps, apps whose messages need replies."""
        src = self.cfg["sources"]
        app = self.app_name(payload.get("app"))
        if app in src["ignore_apps"] or toast.is_own(payload.get("title", ""), payload.get("body", "")):
            return
        n = Notification.from_payload(app, payload)
        n.needs_reply = n.needs_reply or app in src["reply_apps"]
        self.add(n)

    # ---- event handling ------------------------------------------------------
    def handle(self, kind, payload, now):
        if kind == "button":
            r, c, down = payload
            (self.board.press if down else self.board.release)((r, c), now)
        elif kind == "notify":
            self.notify(payload)
        elif kind == "claude":
            self.claude.handle(payload)
        elif kind == "clear":
            self.store.clear_all()

    def drain(self, now):
        while True:
            try:
                kind, payload = self.events.get_nowait()
            except queue.Empty:
                return
            self.handle(kind, payload, now)

    # ---- device ----------------------------------------------------------------
    def keep_connected(self):
        if self.lp.connected:
            if not self.lp.still_present():
                log.warning("Launchpad unplugged")
                self.lp.close()
        elif self.lp.connect():
            self.shown = {}
        else:
            log.debug("Waiting for the Launchpad...")

    def draw(self, now):
        frame = self.board.render(now)
        target = {rc: scale(v, self.brightness) for rc, v in frame.items()}
        self.shown = ease(self.shown, target, frame.instant)
        self.lp.send_frame(self.shown)

    # ---- loop ------------------------------------------------------------------
    def start_sources(self):
        """The desktop's own notifications, where the platform has a source for them."""
        if not self.cfg["sources"]["desktop"]:
            return
        if sys.platform == "win32":
            from .sources import windows_toast
            windows_toast.start(self.submit)
        elif sys.platform.startswith("linux"):
            from .sources import linux_dbus
            linux_dbus.start(self.submit)

    def run(self):
        srv = server.start(self.cfg["server"]["host"], int(self.cfg["server"]["port"]),
                           self.submit, self.store.snapshot)
        self.start_sources()
        toast.setup()
        frame_time = 1.0 / int(self.cfg["device"]["fps"])
        device_check, save = Every(2.0), Every(5.0)
        log.info("Running. Ctrl+C to quit.")
        try:
            while True:
                now = time.monotonic()
                if device_check.due(now):
                    self.keep_connected()
                self.drain(now)
                self.board.tick(now)
                self.draw(now)
                if save.due(now):
                    self.store.save()
                time.sleep(max(0.0, frame_time - (time.monotonic() - now)))
        except KeyboardInterrupt:
            pass
        finally:
            self.store.save()
            self.lp.close()
            srv.shutdown()


def run(cfg):
    App(cfg).run()
