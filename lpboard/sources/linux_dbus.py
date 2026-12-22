"""Linux desktop notifications: watch org.freedesktop.Notifications.Notify on the session bus.

Uses `dbus-monitor` (part of the standard dbus tools on Ubuntu), so no extra
Python packages are needed. Every Notify call carries:
  app_name, replaces_id, app_icon, summary, body, actions[], hints{}, expire_timeout
"""
import logging
import re
import shutil
import subprocess
import threading

log = logging.getLogger(__name__)

MATCH = "interface='org.freedesktop.Notifications',member='Notify'"
_LINE = re.compile(r"^( *)(\w+)\s?(.*)$")


def _unquote(v: str) -> str:
    v = v.strip()
    if v.startswith('"'):
        v = v[1:]
    if v.endswith('"'):
        v = v[:-1]
    return v


def parse_notify(lines):
    """Parse one dbus-monitor Notify block into a dict, or None."""
    top = []  # (type, value) for top-level arguments (indent 3)
    actions, urgency = [], 1
    array_idx = -1
    want_urgency = False
    for line in lines:
        m = _LINE.match(line)
        if not m or (len(m.group(1)) == 0 and top and top[-1][0] == "string"):
            # Continuation of a multi-line string.
            if top and top[-1][0] == "string":
                top[-1] = ("string", top[-1][1] + "\n" + _unquote(line))
            continue
        indent, typ, val = len(m.group(1)), m.group(2), m.group(3)
        if indent == 3:
            top.append((typ, _unquote(val) if typ == "string" else val))
            if typ == "array":
                array_idx += 1
        elif array_idx == 0 and typ == "string":
            actions.append(_unquote(val))
        elif array_idx == 1:
            if typ == "string" and _unquote(val) == "urgency":
                want_urgency = True
            elif want_urgency and typ == "variant":
                um = re.search(r"byte (\d+)", val)
                if um:
                    urgency = int(um.group(1))
                want_urgency = False
    strings = [v for t, v in top if t == "string"]
    uints = [v for t, v in top if t == "uint32"]
    if len(strings) < 4:
        return None
    app_name, _icon, summary, body = strings[0], strings[1], strings[2], strings[3]
    action_keys = actions[0::2]
    needs_reply = any("reply" in a.lower() for a in action_keys)
    replaces = uints[0] if uints else "0"
    return {
        "app": app_name,
        "title": summary,
        "body": re.sub(r"<[^>]+>", "", body),  # strip basic markup
        "needs_reply": needs_reply,
        "urgency": urgency,
        "key": f"dbus:{app_name}:{replaces}" if replaces not in ("0", "") else None,
    }


def start(submit, ignore_apps=()):
    if not shutil.which("dbus-monitor"):
        log.warning("dbus-monitor not found; Linux notification source disabled")
        return
    ignore = {a.lower() for a in ignore_apps}

    def run():
        proc = subprocess.Popen(
            ["dbus-monitor", "--session", MATCH],
            stdout=subprocess.PIPE, text=True, bufsize=1, errors="replace",
        )
        block = None
        for raw in proc.stdout:
            line = raw.rstrip("\n")
            if line.startswith(("method call", "signal", "method return", "error")):
                block = [] if "member=Notify" in line else None
                continue
            if block is None:
                continue
            block.append(line)
            # expire_timeout (int32) is the last argument: the block is complete.
            if line.startswith("   int32 "):
                n = parse_notify(block)
                block = None
                if n and n["app"].lower() not in ignore:
                    submit("notify", n)
        log.warning("dbus-monitor exited")

    threading.Thread(target=run, daemon=True, name="dbus").start()
    log.info("Watching Linux desktop notifications")
