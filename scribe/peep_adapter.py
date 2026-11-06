"""Scribe <-> real PEEP adapter — the glue, and only the glue.

The real PEEP engine lives vendored at ``peep/`` (see
``peep/PROVENANCE.md``: CenturionOversight/peep,
``6232ee4d568e29fccaebb6faaea1d7fe4c9c6716``). It watches
coding-agent / tool execution and has no chat event type, so this
module maps a Scribe chat observation onto a real ``PeepEvent``
and persists it through real PEEP's ``EventStore``.

Mapping (observation adds no interpretation — verbatim only):

- ``ChatEvent`` -> ``PeepEvent`` with
  ``event_type`` ``"chat.message"`` or ``"chat.reply"`` (from ``kind``;
  new types defined HERE, in the adapter — the vendored code is
  never edited, and no existing real-PEEP type fits a chat message),
  ``source_type="chat"``, ``source_id`` = the chat endpoint,
  ``session_id`` = the chat endpoint (a conversation IS a session,
  so ``read_session(endpoint)`` returns that chat's history),
  ``sequence`` = a per-conversation counter resumed from the store,
  ``occurred_at`` = ``when`` parsed as a datetime.
- ``payload`` carries the observation verbatim: ``source``,
  ``sender``, ``text``, ``kind``, ``observer``, ``when_source``,
  ``capture`` — plus ``when`` itself, the original ISO string, so the round-trip
  is byte-identical (the real event model stores ``occurred_at`` as
  a ``datetime``, whose ``isoformat()`` would spell ``Z`` as
  ``+00:00``).
- ``metadata`` carries mapping provenance only
  (``{"adapter": "scribe-peep-adapter"}``) — never interpretation.

This module exposes the interface the Scribe pipeline uses today,
so the pipeline can switch to the real engine with an import
change: ``ChatEvent`` (same fields/validation as the old minimal
``peep/events.py``), ``PeepStore`` with ``append(event)`` /
``count()`` / ``close()`` (+ ``read_all()``), and ``Bridge`` with
``on_event`` + control-payload refusal.

Threading note: real PEEP's ``EventStore`` holds one bare
``sqlite3`` connection with no lock, so it is not safe to share
across the bridge's HTTP threads. This adapter keeps one
``EventStore`` per thread and serialises every operation behind a
single lock; the store is still real PEEP's, just used
thread-safely.
"""
from __future__ import annotations

import json
import sys
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, Literal
import uuid

# --- make the real (vendored, src-layout) peep importable -----------
# ``peep/src`` goes first on sys.path so ``import peep`` resolves to
# the real package. The vendored repo root (``peep/`` itself) has no
# ``__init__.py``; if the scribe repo root was on sys.path first,
# ``peep`` may already sit in sys.modules as an empty namespace
# package shadowing the real one — drop it so the real package wins.
_PEEP_SRC = Path(__file__).resolve().parent.parent / "peep" / "src"
if str(_PEEP_SRC) not in sys.path:
    sys.path.insert(0, str(_PEEP_SRC))
if "peep" in sys.modules and getattr(sys.modules["peep"], "__file__", None) is None:
    del sys.modules["peep"]

from peep.events import PeepEvent, validate_event  # noqa: E402
from peep.store import EventStore  # noqa: E402

__all__ = [
    "OBSERVERS",
    "CAPTURES",
    "Capture",
    "ChatEvent",
    "ChatKind",
    "ChatSource",
    "PeepStore",
    "Bridge",
    "PeepEvent",
    "EventStore",
    "validate_event",
    "utcnow_iso",
    "CHAT_MESSAGE",
    "CHAT_REPLY",
    "to_peep_event",
    "from_peep_event",
    "DEFAULT_PORT",
]

# --- chat event types (adapter-defined; no vendored change) ----------
CHAT_MESSAGE = "chat.message"
CHAT_REPLY = "chat.reply"

ChatKind = Literal["message", "reply"]
ChatSource = Literal["whatsapp", "linkedin", "demo", "other"]

# Where the observation was captured, in the browser. "typed" = the
# local user typed it into a composer box (the primary capture for
# outbound messages). "bus" = the reply arriving on the page's
# event bus (fetch / XHR / WebSocket response, seen by the MAIN-world
# hook). "dom" = the message-list scan, the fallback. Every filed
# fact carries this, so the record always shows which of the two
# places — or the fallback — captured it. Snapshots (a file the
# user handed in) keep "dom": they were never captured live.
Capture = Literal["typed", "bus", "dom"]
CAPTURES = ("typed", "bus", "dom")

# Who observed it. "extension" = the browser observer watching a chat
# the user has open. "snitch" = the user pressed SNITCH to capture
# what they are looking at. "snapshot" = a file the user handed in
# (an official export). "demo" = the bundled demo chat page.
OBSERVERS = ("extension", "snitch", "snapshot", "demo")

# Keys a payload must never contain. PEEP takes observations, never
# instructions: anything shaped like a command is refused at the
# bridge, and re-checked here.
_CONTROL_KEYS = frozenset(
    {"action", "command", "do", "run", "execute", "send", "reply_to", "click", "type"}
)

_ADAPTER_METADATA = {"adapter": "scribe-peep-adapter"}


def utcnow_iso() -> str:
    """Current UTC time as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_when(when: str) -> datetime:
    """Parse an ISO-8601 ``when``; a naive value is read as UTC."""
    dt = datetime.fromisoformat(when.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


# --- ChatEvent: the observation, exactly as it arrived ---------------

@dataclass(frozen=True)
class ChatEvent:
    """One chat event, exactly as observed.

    A fact about the outside world: a message arrived, or a reply
    arrived. It carries no interpretation. The ``kind`` field is
    ``message`` or ``reply`` only — both are observed, not inferred.

    Fields PEEP will NOT add: no sentiment, no summary, no
    appointment/invitation/commitment flag, no judgment. Those are
    derived downstream (``scribe.derive``) and labelled derived there.
    """

    source: ChatSource
    endpoint: str  # the chat / conversation, e.g. a chat title or thread id
    sender: str
    text: str
    when: str = field(default_factory=utcnow_iso)
    kind: ChatKind = "message"
    observer: str = "extension"
    when_source: str = "observed"  # "observed" | "platform" | "export"
    capture: Capture = "dom"
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def __post_init__(self) -> None:
        if self.kind not in ("message", "reply"):
            raise ValueError(f"kind must be message|reply, got {self.kind!r}")
        if self.observer not in OBSERVERS:
            raise ValueError(f"observer must be one of {OBSERVERS}, got {self.observer!r}")
        if self.capture not in CAPTURES:
            raise ValueError(f"capture must be one of {CAPTURES}, got {self.capture!r}")
        if not self.text:
            raise ValueError("text must not be empty: PEEP records what was said")
        if not self.endpoint or not self.sender:
            raise ValueError("endpoint and sender are required provenance")
        try:
            datetime.fromisoformat(self.when.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"when must be ISO-8601, got {self.when!r}") from exc

    def to_dict(self) -> dict:
        """Plain dict, exactly these fields — nothing added, nothing lost."""
        return {
            "event_id": self.event_id,
            "source": self.source,
            "endpoint": self.endpoint,
            "sender": self.sender,
            "text": self.text,
            "when": self.when,
            "kind": self.kind,
            "observer": self.observer,
            "when_source": self.when_source,
            "capture": self.capture,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ChatEvent":
        """Build from an observer payload, refusing control keys."""
        if not isinstance(data, dict):
            raise ValueError("observation must be an object")
        extra = _CONTROL_KEYS & set(data)
        if extra:
            raise ValueError(
                f"refusing observation carrying control keys: {sorted(extra)} — "
                "PEEP takes observations, never instructions"
            )
        allowed = {
            "event_id",
            "source",
            "endpoint",
            "sender",
            "text",
            "when",
            "kind",
            "observer",
            "when_source",
            "capture",
        }
        unknown = set(data) - allowed
        if unknown:
            raise ValueError(f"unknown observation fields: {sorted(unknown)}")
        return cls(
            event_id=data.get("event_id") or str(uuid.uuid4()),
            source=data.get("source", "other"),
            endpoint=data["endpoint"],
            sender=data["sender"],
            text=data["text"],
            when=data.get("when") or utcnow_iso(),
            kind=data.get("kind", "message"),
            observer=data.get("observer", "extension"),
            when_source=data.get("when_source", "observed"),
            capture=data.get("capture", "dom"),
        )

    # -- mapping to / from the real PeepEvent --------------------------

    def to_peep_event(self, sequence: int) -> PeepEvent:
        """Map this observation onto a real ``PeepEvent`` (verbatim)."""
        return to_peep_event(self, sequence)

    @classmethod
    def from_peep_event(cls, event: PeepEvent) -> "ChatEvent":
        """Rebuild the observation a real ``PeepEvent`` carries."""
        return from_peep_event(event)


def to_peep_event(event: ChatEvent, sequence: int) -> PeepEvent:
    """Map a chat observation onto a real ``PeepEvent``.

    The payload is the observation verbatim, including the original
    ``when`` string; ``occurred_at`` is the same instant as a
    datetime, which is what the real event model requires.
    """
    peep_event = PeepEvent(
        event_id=event.event_id,
        event_type=CHAT_MESSAGE if event.kind == "message" else CHAT_REPLY,
        occurred_at=_parse_when(event.when),
        source_type="chat",
        source_id=event.endpoint,
        session_id=event.endpoint,
        sequence=sequence,
        payload={
            "source": event.source,
            "sender": event.sender,
            "text": event.text,
            "kind": event.kind,
            "observer": event.observer,
            "when_source": event.when_source,
            "capture": event.capture,
            "when": event.when,
        },
        metadata=dict(_ADAPTER_METADATA),
        schema_version=1,
    )
    validate_event(peep_event)
    return peep_event


def from_peep_event(event: PeepEvent) -> ChatEvent:
    """Rebuild a ``ChatEvent`` from a real ``PeepEvent``.

    ``when`` comes back from the payload's original string, so the
    round-trip is byte-identical to what the observer sent.
    """
    if event.event_type not in (CHAT_MESSAGE, CHAT_REPLY):
        raise ValueError(f"not a chat event: {event.event_type!r}")
    payload = event.payload
    return ChatEvent(
        event_id=event.event_id,
        source=payload["source"],
        endpoint=event.source_id,
        sender=payload["sender"],
        text=payload["text"],
        when=payload.get("when") or event.occurred_at.isoformat(),
        kind=payload["kind"],
        observer=payload["observer"],
        when_source=payload["when_source"],
        # Events stored before capture existed carry no capture;
        # they came from the DOM scan, which was the only capture.
        capture=payload.get("capture", "dom"),
    )


# --- PeepStore: chat observations in real PEEP's EventStore ----------

class PeepStore:
    """Append-only store for observed chat events, on real PEEP.

    Backed by real PEEP's ``EventStore`` (same SQLite file shape the
    engine itself uses: one ``events`` table, ``event_id`` primary
    key, JSON payload/metadata). A repeat delivery of the same
    ``event_id`` is stored once, as before.
    """

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # One lock serialises every operation; one EventStore per
        # thread, because real PEEP's store holds a bare sqlite3
        # connection (check_same_thread) and no lock of its own.
        self._lock = threading.Lock()
        self._local = threading.local()
        self._closed = False
        # Per-conversation next sequence, resumed from the store on
        # first use for that conversation (max stored sequence + 1).
        self._next_sequence: dict[str, int] = {}

    # -- internals -----------------------------------------------------

    def _store(self) -> EventStore:
        store = getattr(self._local, "store", None)
        if store is None:
            store = EventStore(self.path)
            self._local.store = store
        return store

    def _sequence_for(self, session_id: str) -> int:
        nxt = self._next_sequence.get(session_id)
        if nxt is None:
            existing = self._store().read_session(session_id)
            nxt = max((e.sequence for e in existing), default=-1) + 1
            self._next_sequence[session_id] = nxt
        seq = nxt
        self._next_sequence[session_id] = nxt + 1
        return seq

    @staticmethod
    def _is_chat(event: PeepEvent) -> bool:
        return event.event_type in (CHAT_MESSAGE, CHAT_REPLY)

    # -- the interface the pipeline uses --------------------------------

    def append(self, event: ChatEvent) -> ChatEvent:
        """Store one observed event. A repeat delivery is a no-op."""
        with self._lock:
            if self._closed:
                raise ValueError("PeepStore is closed")
            store = self._store()
            if store.get_event(event.event_id) is not None:
                return event  # already recorded; store once
            peep_event = event.to_peep_event(self._sequence_for(event.endpoint))
            store.append_event(peep_event)
        return event

    def read_all(self) -> list[ChatEvent]:
        """Every chat event, oldest first."""
        with self._lock:
            rows = self._store().read_all()
        return [from_peep_event(e) for e in rows if self._is_chat(e)]

    def count(self) -> int:
        """How many chat events are recorded."""
        with self._lock:
            store = self._store()
            return len(store.query_events(event_type=CHAT_MESSAGE)) + len(
                store.query_events(event_type=CHAT_REPLY)
            )

    def close(self) -> None:
        """Close this store's connections. Reopening = a new PeepStore."""
        with self._lock:
            store = getattr(self._local, "store", None)
            if store is not None:
                store.close()
                self._local.store = None
            self._closed = True


# --- Bridge: the localhost HTTP door the observer knocks on -----------

DEFAULT_PORT = 8765


class Bridge:
    """Loopback HTTP bridge: extension -> PEEP store -> listeners.

    Same door as the old minimal bridge: the browser extension POSTs
    observations to 127.0.0.1 (never 0.0.0.0); the bridge validates
    the payload (a ChatEvent, exact fields, no control keys), hands
    it to the listeners, and stores nothing itself. GET /health
    answers "up"; anything else is 404. The bridge never executes,
    sends, clicks, or types anything.
    """

    def __init__(self, on_event: Callable[[ChatEvent], None] | None = None):
        self.listeners: list[Callable[[ChatEvent], None]] = []
        if on_event is not None:
            self.listeners.append(on_event)

    def add_listener(self, fn: Callable[[ChatEvent], None]) -> None:
        self.listeners.append(fn)

    def receive(self, payload: dict) -> ChatEvent:
        """Validate one observation, store nothing here, fan it out."""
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
