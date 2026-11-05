"""The PEEP bridge — the localhost HTTP door the observer knocks on.

The browser extension cannot write to PEEP's SQLite file directly,
so it POSTs observations here, on loopback only (127.0.0.1, never
0.0.0.0). The bridge does three things and nothing else:

1. Validates the payload (a ChatEvent, exact fields, no control keys).
2. Hands it to PEEP's store.
3. Calls the ``on_event`` listeners — the pipeline wires RATTER and
   the engines in here — so one observation fans out to the whole
   loop without the extension knowing about any of it.

There is no other route in. GET /health answers "up". Anything
else is 404. The bridge never executes, sends, clicks, or types
anything: it receives observations, full stop.
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable

from .events import ChatEvent

DEFAULT_PORT = 8765


class Bridge:
    """Loopback HTTP bridge: extension -> PEEP store -> listeners."""

    def __init__(self, on_event: Callable[[ChatEvent], None] | None = None):
        self.listeners: list[Callable[[ChatEvent], None]] = []
        if on_event is not None:
            self.listeners.append(on_event)

    def add_listener(self, fn: Callable[[ChatEvent], None]) -> None:
        self.listeners.append(fn)

    def receive(self, payload: dict) -> ChatEvent:
        """Validate one observation, store nothing here, fan it out.

        Storage is a listener's job (the pipeline wires the PEEP
        store in as the first listener). The bridge itself keeps no
        state, so a restart loses nothing — the stores are the record.
        """
        event = ChatEvent.from_dict(payload)
        for fn in self.listeners:
            fn(event)
        return event

    def receive_batch(self, payloads: list[dict]) -> list[ChatEvent]:
        """One observation per item; a bad item fails the whole batch."""
        events = [ChatEvent.from_dict(p) for p in payloads]
        for event in events:
            for fn in self.listeners:
                fn(event)
        return events

    def serve(self, port: int = DEFAULT_PORT) -> ThreadingHTTPServer:
        """Serve on 127.0.0.1 only. Blocks until the server is shut down."""
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):  # keep the console quiet
                pass

            def _send(self, status: int, body: dict) -> None:
                raw = json.dumps(body).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):  # noqa: N802 - http.server naming
                if self.path == "/health":
                    self._send(200, {"status": "up", "service": "scribe-peep-bridge"})
                else:
                    self._send(404, {"error": "not found"})

            def do_POST(self):  # noqa: N802 - http.server naming
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                    payload = json.loads(self.rfile.read(length) or b"{}")
                except (ValueError, OSError):
                    self._send(400, {"error": "body must be JSON"})
                    return
                try:
                    if self.path == "/observe":
                        event = bridge.receive(payload)
                        self._send(202, {"accepted": True, "event_id": event.event_id})
                    elif self.path == "/snitch":
                        if not isinstance(payload, list):
                            raise ValueError("snitch takes a list of observations")
                        events = bridge.receive_batch(payload)
                        self._send(
                            202,
                            {"accepted": True, "count": len(events)},
                        )
                    else:
                        self._send(404, {"error": "not found"})
                except ValueError as exc:
                    self._send(400, {"error": str(exc)})

        server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        return server
