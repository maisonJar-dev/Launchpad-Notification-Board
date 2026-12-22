"""Bring an already-open window or browser tab to the front (Windows, via UI Automation).

`focus_existing(words)` first checks the titles of app windows (desktop apps win), then the
tabs of every browser window. The first title containing one of `words` (case-insensitive)
is selected and brought to the front.
"""
import ctypes
import logging
import os
import sys

log = logging.getLogger(__name__)
# Matched by process, not window class: Electron apps (Claude, Slack...) share Chrome's class.
BROWSER_EXES = {"firefox.exe", "chrome.exe", "msedge.exe", "brave.exe", "opera.exe", "vivaldi.exe"}
TAB_DEPTH = 8  # how deep the tab strip sits in a browser window's UI tree
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


def _exe_name(pid) -> str:
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return ""
    try:
        buf, size = ctypes.create_unicode_buffer(260), ctypes.c_ulong(260)
        ok = k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
        return os.path.basename(buf.value).lower() if ok else ""
    finally:
        k32.CloseHandle(h)


def _matches(title, words):
    title = (title or "").lower()
    return any(w.lower() in title for w in words)


def _tabs(auto, win):
    for c, _ in auto.WalkControl(win, maxDepth=TAB_DEPTH):
        if c.ControlTypeName == "TabItemControl":
            yield c


def _select_tab(tab):
    try:
        tab.GetSelectionItemPattern().Select()
    except Exception:
        tab.Click(simulateMove=False)


def _focus_windows(words) -> bool:
    import uiautomation as auto
    with auto.UIAutomationInitializerInThread():
        windows = [w for w in auto.GetRootControl().GetChildren() if w.Name]
        browsers = [w for w in windows if _exe_name(w.ProcessId) in BROWSER_EXES]
        for win in windows:
            if win not in browsers and _matches(win.Name, words):
                win.SetActive()
                return True
        for win in browsers:
            tab = next((t for t in _tabs(auto, win) if _matches(t.Name, words)), None)
            if tab is not None:
                win.SetActive()
                _select_tab(tab)
                return True
    return False


def focus_existing(words) -> bool:
    """True if a matching window/tab was brought to the front. Never raises."""
    if not words or sys.platform != "win32":
        return False
    try:
        return _focus_windows(words)
    except Exception as e:
        log.warning("Couldn't look for an open window: %s", e)
        return False
