"""Cross-platform 'open this': URLs, URIs like spotify:, files, or command lists."""
import logging
import os
import subprocess
import sys
import threading
import webbrowser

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


def open_target(target):
    """Never blocks the render loop; failures are logged, not raised."""
    if not target:
        return

    def go():
        try:
            _open(target)
        except Exception as e:
            log.warning("Couldn't open %r: %s", target, e)

    threading.Thread(target=go, daemon=True).start()
