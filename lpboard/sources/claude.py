"""Claude Code hook payloads -> board state.

UserPromptSubmit     -> session is working (spinner); clears its "your turn" notification
                        and any desktop notifications from the Claude app
Stop / Notification  -> session stopped working; "your turn" notification that needs a reply
SessionEnd           -> forget the session
"""
import os

from ..store import Notification, Store


def session_key(data) -> str:
    return f"claude:{data.get('session_id') or 'default'}"


class ClaudeActivity:
    """Which Claude sessions are working right now, fed by hook payloads."""

    def __init__(self, store: Store, on_notification):
        self.store = store
        self.on_notification = on_notification  # called with each new Notification
        self.working = set()

    @property
    def busy(self) -> bool:
        return bool(self.working)

    def handle(self, data: dict):
        event = data.get("hook_event_name") or data.get("event") or ""
        key = session_key(data)
        if event == "UserPromptSubmit":
            self.store.remove_key(key)
            # You've replied, so the Claude app's own desktop notifications are stale too.
            # Other sessions' "your turn" notifications (keys "claude:...") stay.
            self.store.remove_if(lambda n: n.app == "claude" and not (n.key or "").startswith("claude:"))
            self.working.add(key)
        elif event in ("Stop", "Notification"):
            self.working.discard(key)
            self.on_notification(self.store.add(self._your_turn(event, data, key)))
        elif event == "SessionEnd":
            self.store.remove_key(key)
            self.working.discard(key)

    @staticmethod
    def _your_turn(event, data, key) -> Notification:
        project = os.path.basename((data.get("cwd") or "").rstrip("/\\")) or "Claude"
        if event == "Stop":
            title = f"{project}: done, your turn"
        else:
            title = f"{project}: {data.get('message') or 'Claude needs your input'}"
        return Notification(app="claude", title=title, needs_reply=True, urgency=2, key=key)
