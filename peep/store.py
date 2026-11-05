"""PEEP's EventStore — SQLite, append-only, local.

One table, one rule: rows are only ever inserted. There is no
UPDATE and no DELETE anywhere in this module — the record of what
PEEP saw cannot be edited after the fact. If a row is wrong, the
correction is a new row, never a rewrite.

The store holds exactly what the observer sent. It adds nothing:
no derived kind, no score, no summary. ``event_id`` is unique, so
the same observation delivered twice is stored once.
"""
from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

from .events import ChatEvent

_SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT UNIQUE NOT NULL,
    source TEXT NOT NULL,
    endpoint TEXT NOT NULL,
    sender TEXT NOT NULL,
    text TEXT NOT NULL,
    observed_when TEXT NOT NULL,
    kind TEXT NOT NULL,
    observer TEXT NOT NULL,
    when_source TEXT NOT NULL
);
"""


class PeepStore:
    """Append-only SQLite store for observed chat events."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # The bridge serves observations on its own threads, so the
        # connection must be usable across threads; a lock serialises
        # access instead of pretending threads do not exist.
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.execute(_SCHEMA)
        self._conn.commit()

    def append(self, event: ChatEvent) -> ChatEvent:
        """Store one observed event. A repeat delivery is a no-op."""
        with self._lock:
            self._conn.execute(
                "INSERT OR IGNORE INTO events"
                " (event_id, source, endpoint, sender, text, observed_when,"
                "  kind, observer, when_source) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    event.event_id,
                    event.source,
                    event.endpoint,
                    event.sender,
                    event.text,
                    event.when,
                    event.kind,
                    event.observer,
                    event.when_source,
                ),
            )
            self._conn.commit()
        return event

    def read_all(self) -> list[ChatEvent]:
        """Every event, oldest first."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT event_id, source, endpoint, sender, text, observed_when,"
                " kind, observer, when_source FROM events ORDER BY id"
            ).fetchall()
        return [
            ChatEvent(
                event_id=r[0],
                source=r[1],
                endpoint=r[2],
                sender=r[3],
                text=r[4],
                when=r[5],
                kind=r[6],
                observer=r[7],
                when_source=r[8],
            )
            for r in rows
        ]

    def count(self) -> int:
        """How many events are recorded."""
        with self._lock:
            (n,) = self._conn.execute("SELECT COUNT(*) FROM events").fetchone()
        return n

    def close(self) -> None:
        self._conn.close()
