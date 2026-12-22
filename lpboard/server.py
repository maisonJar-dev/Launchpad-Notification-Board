"""Local HTTP endpoint so any script (or a Claude Code hook) can raise a notification.

POST /notify  {"app": "slack", "title": "...", "body": "...", "needs_reply": true, "url": "...", "key": "..."}
POST /claude  a Claude Code hook payload (hook_event_name, session_id, cwd, ...)
POST /clear   clear every notification
GET  /state   current notifications as JSON
"""
import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

log = logging.getLogger(__name__)
MAX_BODY = 64 * 1024


def start(host, port, submit, snapshot):
    """submit(kind, payload) queues work for the main loop; snapshot() returns state."""

    class Handler(BaseHTTPRequestHandler):
        def _reply(self, code, obj):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/state":
                self._reply(200, snapshot())
            elif self.path == "/health":
                self._reply(200, {"ok": True})
            else:
                self._reply(404, {"error": "not found"})

        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                self._reply(413, {"error": "too large"})
                return
            raw = self.rfile.read(length) if length else b"{}"
            try:
                data = json.loads(raw or b"{}")
                if not isinstance(data, dict):
                    raise ValueError
            except ValueError:
                self._reply(400, {"error": "body must be a JSON object"})
                return
            route = self.path.rstrip("/")
            if route == "/notify":
                if not data.get("app"):
                    self._reply(400, {"error": "app is required"})
                    return
                submit("notify", data)
            elif route == "/claude":
                submit("claude", data)
            elif route == "/clear":
                submit("clear", data)
            else:
                self._reply(404, {"error": "not found"})
                return
            self._reply(202, {"ok": True})

        def log_message(self, fmt, *args):
            log.debug("http: " + fmt, *args)

    srv = ThreadingHTTPServer((host, port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True, name="http").start()
    log.info("Listening on http://%s:%d", host, port)
    return srv
