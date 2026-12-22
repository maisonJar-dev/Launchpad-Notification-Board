"""Cross-platform 'open this': URLs, URIs like spotify:, files, or command lists."""
import logging
import os
import subprocess
import sys
import threading
import webbrowser

from .focus import focus_existing

log = logging.getLogger(__name__)


def _open(target):
    if isinstance(target, list):
        subprocess.Popen(target)
    elif target.startswith(("http://", "https://")):
        webbrowser.open(target)
    elif sys.platform == "win32":
        os.startfile(target)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", target])
    else:
        subprocess.Popen(["xdg-open", target])


def app_installed(uri) -> bool:
    """Is a desktop app registered for this URI scheme (e.g. 'discord:')? Windows only."""
    if not uri or sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, uri.split(":", 1)[0]) as k:
            winreg.QueryValueEx(k, "URL Protocol")
        return True
    except OSError:
        return False


def open_target(target, find=(), app=None):
    """In order: switch to an open window/tab whose title contains one of `find`; launch
    the desktop app (`app`, a URI like 'discord:') if it's installed; open `target`.
    Never blocks the render loop; failures are logged, not raised."""
    if not (target or find or app):
        return

    def go():
        try:
            if focus_existing(find):
                return
            choice = app if app_installed(app) else target
            if choice:
                _open(choice)
        except Exception as e:
            log.warning("Couldn't open %r: %s", target or app, e)

    threading.Thread(target=go, daemon=True).start()
