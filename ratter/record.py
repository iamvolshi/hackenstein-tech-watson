"""RATTER's log — hash-chained, append-only JSONL, on disk.

Format, one entry per line::

    {"seq": 1, "when": "...", "event_id": "...", "source": "...",
     "endpoint": "...", "sender": "...", "text": "...",
     "kind": "message", "observer": "extension",
     "prev_hash": "GENESIS", "hash": "<sha256 hex>"}

``hash`` is SHA-256 over the entry's immutable core plus the
previous entry's hash, fields joined with ``\\x1f`` — the same
shape as the KATIE Python port's chain (``scribe.engines.kid``).
The first entry's ``prev_hash`` is ``GENESIS``. Nothing here ever
rewrites a line: ``append`` only adds to the end of the file.

Verification recomputes every hash and every link. It fails on:
a changed line, a deleted line, a reordered line, or a line added
by hand without going through ``append``.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

GENESIS = "GENESIS"
_SEP = "\x1f"


def _hash_entry(core: dict, prev_hash: str) -> str:
    """SHA-256 over the entry core + previous hash, \\x1f-joined."""
    parts = [
        str(core["seq"]),
        core["when"],
        core["event_id"],
        core["source"],
        core["endpoint"],
        core["sender"],
        core["text"],
        core["kind"],
        core["observer"],
        prev_hash,
    ]
    return hashlib.sha256(_SEP.join(parts).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class RatterEntry:
    """One RATTER record — a PEEP observation, independently logged."""

    seq: int
    when: str
    event_id: str
    source: str
    endpoint: str
    sender: str
    text: str
    kind: str
    observer: str
    prev_hash: str
    hash: str

    def to_dict(self) -> dict:
        return {
            "seq": self.seq,
            "when": self.when,
            "event_id": self.event_id,
            "source": self.source,
            "endpoint": self.endpoint,
            "sender": self.sender,
            "text": self.text,
            "kind": self.kind,
            "observer": self.observer,
            "prev_hash": self.prev_hash,
            "hash": self.hash,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "RatterEntry":
        return cls(
            seq=data["seq"],
            when=data["when"],
            event_id=data["event_id"],
            source=data["source"],
            endpoint=data["endpoint"],
            sender=data["sender"],
            text=data["text"],
            kind=data["kind"],
            observer=data["observer"],
            prev_hash=data["prev_hash"],
            hash=data["hash"],
        )


class RatterLog:
    """The independent record: one hash-chained JSONL file."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.touch()

    def read_all(self) -> list[RatterEntry]:
        """Every entry, oldest first. An empty file reads as no record."""
        entries = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                entries.append(RatterEntry.from_dict(json.loads(line)))
        return entries

    def append(self, event: dict) -> RatterEntry:
        """Log one observed event. Returns the entry as written."""
        existing = self.read_all()
        prev_hash = existing[-1].hash if existing else GENESIS
        core = {
            "seq": len(existing) + 1,
            "when": event["when"],
            "event_id": event["event_id"],
            "source": event["source"],
            "endpoint": event["endpoint"],
            "sender": event["sender"],
            "text": event["text"],
            "kind": event["kind"],
            "observer": event["observer"],
        }
        entry = RatterEntry(
            **core, prev_hash=prev_hash, hash=_hash_entry(core, prev_hash)
        )
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry.to_dict()) + "\n")
        return entry

    def verify(self) -> tuple[bool, str]:
        """Recompute the whole chain. (True, ...) or (False, reason)."""
        return verify_entries(self.read_all())


def verify_entries(entries: list[RatterEntry]) -> tuple[bool, str]:
    """Verify a list of entries in order, without touching disk."""
    prev_hash = GENESIS
    for index, entry in enumerate(entries):
        if entry.seq != index + 1:
            return False, f"seq break at line {index + 1}: got {entry.seq}"
        if entry.prev_hash != prev_hash:
            return False, f"prev_hash break at seq {entry.seq}"
        core = {
            "seq": entry.seq,
            "when": entry.when,
            "event_id": entry.event_id,
            "source": entry.source,
            "endpoint": entry.endpoint,
            "sender": entry.sender,
            "text": entry.text,
            "kind": entry.kind,
            "observer": entry.observer,
        }
        if entry.hash != _hash_entry(core, prev_hash):
            return False, f"hash mismatch at seq {entry.seq}: entry was changed"
        prev_hash = entry.hash
    return True, f"chain ok: {len(entries)} entries"


def verify_file(path: str | Path) -> tuple[bool, str]:
    """Verify the RATTER log at ``path``. A missing file is empty, not broken."""
    path = Path(path)
    if not path.exists():
        return True, "chain ok: 0 entries"
    return RatterLog(path).verify()
