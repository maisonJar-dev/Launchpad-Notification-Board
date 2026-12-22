"""Windows desktop notifications via UserNotificationListener.

Works unpackaged as long as Windows allows notification access (Settings > Privacy &
security > Notifications). The live NotificationChanged event needs package identity, so
this polls the Action Center instead and reports toasts it hasn't seen before.
Notifications already present when the board starts are not replayed.
"""
import asyncio
import logging
import threading

log = logging.getLogger(__name__)
POLL_SECONDS = 1.0


def _texts(winrt, user_notification):
    binding = user_notification.notification.visual.get_binding(
        winrt["KnownNotificationBindings"].toast_generic)
    if not binding:
        return []
    # Windows pads missing lines with whitespace; keep only real text.
    return [t.text.strip() for t in binding.get_text_elements() if t.text.strip()]


def _to_payload(winrt, n):
    try:
        app = n.app_info.display_info.display_name if n.app_info else "unknown"
    except OSError:
        app = "unknown"
    texts = _texts(winrt, n)
    return {
        "app": app,
        "title": texts[0] if texts else "",
        "body": "\n".join(texts[1:]),
        "key": f"win:{n.id}",
    }


async def _poll(submit, winrt):
    listener = winrt["UserNotificationListener"].current
    status = await listener.request_access_async()
    if status != winrt["Allowed"]:
        log.warning("Windows notification access is %s; enable it under Settings > Privacy & "
                    "security > Notifications", status)
        return
    toast = winrt["NotificationKinds"].TOAST
    seen = {n.id for n in await listener.get_notifications_async(toast)}
    log.info("Watching Windows notifications (%d already in Action Center)", len(seen))
    while True:
        await asyncio.sleep(POLL_SECONDS)
        try:
            current = list(await listener.get_notifications_async(toast))
        except OSError as e:
            log.debug("poll failed: %s", e)
            continue
        for n in current:
            if n.id not in seen:
                submit("notify", _to_payload(winrt, n))
        seen = {n.id for n in current}


def _load_winrt():
    from winrt.windows.ui.notifications import KnownNotificationBindings, NotificationKinds
    from winrt.windows.ui.notifications.management import (
        UserNotificationListener, UserNotificationListenerAccessStatus)
    return {
        "KnownNotificationBindings": KnownNotificationBindings,
        "NotificationKinds": NotificationKinds,
        "UserNotificationListener": UserNotificationListener,
        "Allowed": UserNotificationListenerAccessStatus.ALLOWED,
    }


def start(submit):
    try:
        winrt = _load_winrt()
    except ImportError:
        log.warning("WinRT packages missing (reinstall with pip install -e .); Windows source disabled")
        return

    def run():
        try:
            asyncio.run(_poll(submit, winrt))
        except Exception:
            log.exception("Windows notification source stopped")

    threading.Thread(target=run, daemon=True, name="winnotify").start()
