"""Notification store: thread-safe, urgency-ordered, persisted to JSON."""
import json
import logging
import threading
import time
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)


@dataclass
class Notification:
    app: str
    title: str = ""
    body: str = ""
    needs_reply: bool = False
    urgency: int = 1  # 0 low, 1 normal, 2 critical
    url: Optional[str] = None
    key: Optional[str] = None  # same key replaces the earlier notification
    read: bool = False
    ts: float = field(default_factory=time.time)
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])

    @classmethod
    def from_payload(cls, app: str, d: dict) -> "Notification":
        """Build from an untrusted JSON payload (HTTP or a notification source)."""
        return cls(
            app=app,
            title=str(d.get("title") or "")[:200],
            body=str(d.get("body") or "")[:500],
            needs_reply=bool(d.get("needs_reply", False)),
            urgency=max(0, min(2, int(d.get("urgency", 1)))),
            url=d.get("url") or None,
            key=d.get("key") or None,
        )

    def rank(self):
        """Lower sorts first: unread needs-reply, unread, then by urgency and recency."""
        return (
            self.read,
            not self.needs_reply,
            -self.urgency,
            -self.ts,
        )


class Store:
    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.RLock()
        self.items: dict[str, Notification] = {}
        self.snoozed: dict[str, float] = {}
        self.dirty = False

    # ---- persistence -------------------------------------------------
    def load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return
        except (OSError, ValueError) as e:
            log.warning("Couldn't read %s: %s", self.path, e)
            return
        with self.lock:
            for d in data.get("items", []):
                try:
                    n = Notification(**d)
                    self.items[n.id] = n
                except TypeError:
                    continue
            self.snoozed = {k: float(v) for k, v in data.get("snoozed", {}).items()}

    def save(self):
        with self.lock:
            if not self.dirty:
                return
            data = {"items": [asdict(n) for n in self.items.values()], "snoozed": self.snoozed}
            self.dirty = False
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
            tmp.replace(self.path)
        except OSError as e:
            log.warning("Couldn't save state: %s", e)

    # ---- mutations -----------------------------------------------------
    def add(self, n: Notification) -> Notification:
        with self.lock:
            if n.key:
                for old in [o for o in self.items.values() if o.key == n.key]:
                    del self.items[old.id]
            self.items[n.id] = n
            self.dirty = True
        return n

    def remove_if(self, pred):
        """Remove every notification for which pred(n) is true."""
        with self.lock:
            for nid in [i for i, n in self.items.items() if pred(n)]:
                del self.items[nid]
                self.dirty = True

    def remove_key(self, key: str):
        self.remove_if(lambda n: n.key == key)

    def mark_read(self, nid: str):
        with self.lock:
            n = self.items.get(nid)
            if n:
                n.read = True
                n.needs_reply = False
                self.dirty = True

    def dismiss(self, nid: str):
        with self.lock:
            if self.items.pop(nid, None):
                self.dirty = True

    def mark_all_read(self, app: str):
        with self.lock:
            for n in self.items.values():
                if n.app == app:
                    n.read = True
                    n.needs_reply = False
            self.dirty = True

    def clear_app(self, app: str):
        self.remove_if(lambda n: n.app == app)

    def clear_all(self):
        with self.lock:
            self.items.clear()
            self.dirty = True

    def toggle_snooze(self, app: str, seconds: float):
        with self.lock:
            if self.is_snoozed(app):
                self.snoozed.pop(app, None)
            else:
                self.snoozed[app] = time.time() + seconds
            self.dirty = True

    # ---- queries -------------------------------------------------------
    def is_snoozed(self, app: str) -> bool:
        until = self.snoozed.get(app)
        return bool(until and until > time.time())

    def unread_count(self, app: Optional[str] = None) -> int:
        with self.lock:
            return sum(1 for n in self.items.values() if not n.read and (app is None or n.app == app))

    def needs_reply(self, app: str) -> bool:
        with self.lock:
            return any(n.app == app and n.needs_reply and not n.read for n in self.items.values())

    def any_needs_reply(self) -> bool:
        with self.lock:
            return any(n.needs_reply and not n.read for n in self.items.values())

    def items_for(self, app: str):
        with self.lock:
            return sorted((n for n in self.items.values() if n.app == app), key=Notification.rank)

    def apps_sorted(self, pinned):
        """Apps that have notifications, pinned apps first, then by most urgent item."""
        with self.lock:
            best = {}
            for n in self.items.values():
                r = n.rank()
                if n.app not in best or r < best[n.app]:
                    best[n.app] = r

        def key(app):
            pin = pinned.index(app) if app in pinned else len(pinned)
            return (pin, best[app])

        return sorted(best, key=key)

    def snapshot(self):
        with self.lock:
            return {
                "unread": self.unread_count(),
                "items": [asdict(n) for n in sorted(self.items.values(), key=Notification.rank)],
                "snoozed": {k: v for k, v in self.snoozed.items() if v > time.time()},
            }
