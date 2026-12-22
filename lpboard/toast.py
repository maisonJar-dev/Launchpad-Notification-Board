"""Show a desktop notification (Windows toast / Linux notify-send).

The board's own sources would read these back as new notifications, so every toast shown
here is remembered briefly and `is_own()` lets the main loop skip it.
"""
import logging
import shutil
import subprocess
import sys
import threading
import time
from xml.sax.saxutils import escape

log = logging.getLogger(__name__)
APP_NAME = "Launchpad Board"
APP_ID = "LaunchpadBoard"  # Windows AppUserModelID
OWN_TTL = 10.0  # seconds to recognise our own toast when a source reads it back

_recent: dict[tuple, float] = {}
_lock = threading.Lock()


def _key(title, body):
    return ((title or "").strip(), (body or "").strip())


def _remember(title, body):
    now = time.monotonic()
    with _lock:
        for k in [k for k, t in _recent.items() if now - t > OWN_TTL]:
            del _recent[k]
        _recent[_key(title, body)] = now


def is_own(title, body) -> bool:
    with _lock:
        t = _recent.get(_key(title, body))
    return t is not None and time.monotonic() - t <= OWN_TTL


def register_windows_app_id():
    """Windows only shows banners for registered app ids; an unregistered one goes
    straight to the Action Center. Registering is a per-user registry key, no admin."""
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\AppUserModelId\{APP_ID}") as k:
        winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, APP_NAME)


def _show_windows(title, body):
    from winrt.windows.data.xml.dom import XmlDocument
    from winrt.windows.ui.notifications import ToastNotification, ToastNotificationManager
    lines = "".join(f"<text>{escape(t)}</text>" for t in (title, body) if t)
    doc = XmlDocument()
    doc.load_xml(f'<toast><visual><binding template="ToastGeneric">{lines}</binding></visual></toast>')
    ToastNotificationManager.create_toast_notifier(APP_ID).show(ToastNotification(doc))


def _show_linux(title, body):
    if shutil.which("notify-send"):
        subprocess.Popen(["notify-send", "-a", APP_NAME, title, body])


def setup():
    """Call once at start-up."""
    if sys.platform == "win32":
        try:
            register_windows_app_id()
        except OSError as e:
            log.warning("Couldn't register the app id; pop-ups may skip the banner: %s", e)


def show(title: str, body: str = ""):
    """Never raises; failures are logged."""
    _remember(title, body)
    try:
        if sys.platform == "win32":
            _show_windows(title, body)
        elif sys.platform.startswith("linux"):
            _show_linux(title, body)
    except Exception as e:
        log.warning("Couldn't show desktop notification: %s", e)
