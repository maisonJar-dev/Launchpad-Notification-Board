"""Command line.

  python -m lpboard run                  start the board
  python -m lpboard send slack "Hi" --reply
  python -m lpboard demo                 send a few test notifications
  python -m lpboard hook                 Claude Code hook: reads the hook JSON on stdin
  python -m lpboard clear
"""
import argparse
import json
import logging
import sys
import time
import urllib.request

from . import config


def _post(cfg, path, data, timeout=2.0):
    url = f"http://{cfg['server']['host']}:{cfg['server']['port']}{path}"
    req = urllib.request.Request(url, data=json.dumps(data).encode(),
                                 headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=timeout).read()


def main(argv=None):
    p = argparse.ArgumentParser(prog="lpboard")
    p.add_argument("--config", help="path to config.toml")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run")
    s = sub.add_parser("send")
    s.add_argument("app")
    s.add_argument("title", nargs="?", default="")
    s.add_argument("--body", default="")
    s.add_argument("--reply", action="store_true", help="needs a reply")
    s.add_argument("--url")
    sub.add_parser("demo")
    sub.add_parser("hook")
    sub.add_parser("clear")
    a = p.parse_args(argv)

    logging.basicConfig(level=logging.DEBUG if a.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg = config.load(a.config)

    if a.cmd == "run":
        from .app import run
        run(cfg)
    elif a.cmd == "send":
        _post(cfg, "/notify", {"app": a.app, "title": a.title, "body": a.body,
                               "needs_reply": a.reply, "url": a.url})
    elif a.cmd == "demo":
        for app, title, reply, wait in [
            ("slack", "Sam: are you free?", True, 3.0),
            ("gmail", "Invoice #42", False, 0.8),
            ("gmail", "Weekly digest", False, 3.0),
            ("discord", "@you in #general", True, 3.0),
        ]:
            _post(cfg, "/notify", {"app": app, "title": title, "needs_reply": reply})
            time.sleep(wait)
        _post(cfg, "/claude", {"hook_event_name": "Stop", "session_id": "demo", "cwd": "demo"})
    elif a.cmd == "hook":
        # Never fail or slow Claude Code down: swallow every error, exit 0.
        try:
            data = json.loads(sys.stdin.read() or "{}")
            _post(cfg, "/claude", data, timeout=1.0)
        except Exception:
            pass
    elif a.cmd == "clear":
        _post(cfg, "/clear", {})


if __name__ == "__main__":
    main()
