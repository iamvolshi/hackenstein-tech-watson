"""The interface HTTP server — loopback only, nothing on the network.

Plain words: this is the local page's way of talking to the
backend (``scribe/interface.py``). It listens on 127.0.0.1 only,
so only this machine can reach it. JSON in, JSON out. Bad input
gets a plain 400; anything unknown gets a 404. No secrets in
any response.

The page itself (``scribe/interface_page.html``) is owned by
another builder — this server serves it if it exists, and says
so plainly with a 404 if it does not. It never creates the page.
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .interface import ENDPOINT

_PAGE = Path(__file__).resolve().parent / "interface_page.html"


def _read_json(handler: BaseHTTPRequestHandler) -> dict:
    """The request body as JSON. Empty body reads as {}."""
    length = int(handler.headers.get("Content-Length") or 0)
    if length <= 0:
        return {}
    raw = handler.rfile.read(length)
    try:
        body = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise ValueError("request body must be JSON") from None
    if not isinstance(body, dict):
        raise ValueError("request body must be a JSON object")
    return body


def _handler_for(interface):
    """A request handler bound to one interface."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # noqa: D102 - keep the server quiet
            pass

        def _send(self, code: int, payload, ctype: str | None = None) -> None:
            if ctype is None:
                if isinstance(payload, (dict, list)):
                    body = json.dumps(payload).encode("utf-8")
                    ctype = "application/json"
                else:
                    body = str(payload).encode("utf-8")
                    ctype = "text/plain; charset=utf-8"
            else:
                body = str(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _bad(self, message: str) -> None:
            self._send(400, {"error": str(message)})

        def _need(self, query: dict, name: str) -> str:
            values = query.get(name)
            if not values or not values[0]:
                raise ValueError(f"missing query value: {name}")
            return values[0]

        def do_GET(self):  # noqa: N802 - BaseHTTPRequestHandler name
            parsed = urlparse(self.path)
            query = parse_qs(parsed.query)
            try:
                if parsed.path == "/":
                    if _PAGE.is_file():
                        self._send(
                            200, _PAGE.read_text(encoding="utf-8"),
                            "text/html; charset=utf-8",
                        )
                    else:
                        self._send(
                            404,
                            "no interface page yet — interface_page.html "
                            "is owned by another builder",
                        )
                elif parsed.path == "/api/status":
                    self._send(200, interface.status())
                elif parsed.path == "/api/days":
                    self._send(200, {"days": interface.days()})
                elif parsed.path == "/api/day":
                    self._send(200, interface.day(self._need(query, "date")))
                elif parsed.path == "/api/search":
                    self._send(200, {"results": interface.search(
                        self._need(query, "q"))})
                elif parsed.path == "/api/record":
                    found = interface.record_for(self._need(query, "event_id"))
                    if found is None:
                        self._send(404, {"error": "no such record event"})
                    else:
                        self._send(200, found)
                elif parsed.path == "/api/sherlock/tasks":
                    self._send(200, {"tasks": interface.tasks()})
                elif parsed.path == "/api/rosie/result":
                    result = interface.hand_result(self._need(query, "uuid"))
                    self._send(200, {"result": result})
                else:
                    self._send(404, {"error": "no such route"})
            except ValueError as exc:
                self._bad(exc)
            except Exception as exc:  # noqa: BLE001 - a 400, not a crash
                self._bad(exc)

        def do_POST(self):  # noqa: N802 - BaseHTTPRequestHandler name
            parsed = urlparse(self.path)
            try:
                body = _read_json(self)
                if parsed.path == "/api/talk":
                    if not body.get("text"):
                        raise ValueError("talk needs 'text'")
                    self._send(200, interface.talk(
                        body["text"], body.get("persona", "scribe")))
                elif parsed.path == "/api/close-day":
                    self._send(200, interface.close_day_button())
                elif parsed.path == "/api/reason-grey":
                    self._send(200, interface.reason_grey_list())
                elif parsed.path == "/api/observing":
                    if "on" not in body:
                        raise ValueError("observing needs 'on': true or false")
                    self._send(200, interface.set_observing(
                        body["on"], body.get("hosts")))
                elif parsed.path == "/api/sherlock/requisition":
                    if not body.get("query"):
                        raise ValueError("requisition needs 'query'")
                    self._send(200, interface.requisition(
                        body["query"], body.get("endpoint") or ENDPOINT))
                elif parsed.path == "/api/sherlock/deliver":
                    if not body.get("task_id"):
                        raise ValueError("deliver needs 'task_id'")
                    self._send(200, interface.deliver(body["task_id"]))
                elif parsed.path == "/api/rosie/environment":
                    if not body.get("workspace"):
                        raise ValueError("environment needs 'workspace'")
                    self._send(200, interface.set_environment(body["workspace"]))
                elif parsed.path == "/api/rosie/request":
                    if not body.get("cmd"):
                        raise ValueError("request needs 'cmd'")
                    self._send(200, interface.request_hand(
                        body["cmd"], body.get("cwd"), body.get("timeout", 120)))
                elif parsed.path == "/api/rosie/approve":
                    if not body.get("uuid"):
                        raise ValueError("approve needs 'uuid'")
                    self._send(200, interface.approve_hand(body["uuid"]))
                else:
                    self._send(404, {"error": "no such route"})
            except ValueError as exc:
                self._bad(exc)
            except Exception as exc:  # noqa: BLE001 - a 400, not a crash
                self._bad(exc)

    return Handler


def serve(interface, port: int = 0) -> ThreadingHTTPServer:
    """Start the loopback-only server. Returns the server object.

    Binds 127.0.0.1 only. ``port=0`` asks the system for a free
    port — read the real one back from ``server.server_address``.
    Runs on a daemon thread; shut it down with
    ``server.shutdown()`` + ``server.server_close()``.
    """
    import threading

    server = ThreadingHTTPServer(("127.0.0.1", port), _handler_for(interface))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server
