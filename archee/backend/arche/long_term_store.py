"""
Long-term store primitives for ARCHEngine.

LongTermStore owns consolidated memory records. It does not decide placement,
retrieve candidates, preserve heritage, query HIVE, or execute archive writes.

MemoryManager decides where something should live.
LongTermStore holds consolidated records.
ARK preserves experience beyond ordinary working memory.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4


LONG_TERM_STORE_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for long-term store records."""
    return datetime.now(UTC).isoformat()


class LongTermRecordKind(str, Enum):
    """Kinds of consolidated long-term records."""

    FACT = "fact"
    PREFERENCE = "preference"
    PATTERN = "pattern"
    LESSON = "lesson"
    RELATIONSHIP = "relationship"
    WARNING = "warning"
    NOTE = "note"


@dataclass(slots=True)
class LongTermRecord:
    """A consolidated memory record below ARK-level preservation."""

    record_id: str = field(default_factory=lambda: str(uuid4()))
    kind: LongTermRecordKind = LongTermRecordKind.NOTE
    content: str = ""
    source_ids: list[str] = field(default_factory=list)
    confidence: float = 0.0
    created_at: str = field(default_factory=now_utc_iso)
    modified_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable long-term record snapshot."""
        return asdict(self)

    def touch(self) -> None:
        """Mark the record as changed."""
        self.modified_at = now_utc_iso()


@dataclass(slots=True)
class LongTermStoreTrace:
    """Operator-visible trace for long-term store activity."""

    trace_id: str = field(default_factory=lambda: str(uuid4()))
    accepted: list[LongTermRecord] = field(default_factory=list)
    rejected: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable long-term store trace snapshot."""
        return asdict(self)

    def accept(self, record: LongTermRecord) -> LongTermRecord:
        """Append an accepted long-term record."""
        self.accepted.append(record)
        return record

    def reject(
        self,
        *,
        source_id: str | None = None,
        reason: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Append a rejected consolidation candidate."""
        rejected = {
            "source_id": source_id,
            "reason": reason,
            "metadata": dict(metadata or {}),
            "created_at": now_utc_iso(),
        }
        self.rejected.append(rejected)
        return rejected


@dataclass(slots=True)
class LongTermStore:
    """Inert consolidated memory container.

    This store does not retrieve, rank, summarize, archive, or decide placement.
    It only holds records already chosen for long-term memory.
    """

    store_id: str = field(default_factory=lambda: str(uuid4()))
    records: list[LongTermRecord] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    modified_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable long-term store snapshot."""
        return asdict(self)

    def add(self, record: LongTermRecord) -> LongTermRecord:
        """Add a consolidated record without retrieving or archiving it."""
        self.records.append(record)
        self.touch()
        return record

    def find(self, record_id: str) -> LongTermRecord | None:
        """Find a long-term record by id."""
        for record in self.records:
            if record.record_id == record_id:
                return record
        return None

    def remove(self, record_id: str) -> LongTermRecord | None:
        """Remove a record from the store without deleting any upstream source."""
        for index, record in enumerate(self.records):
            if record.record_id == record_id:
                removed = self.records.pop(index)
                self.touch()
                return removed
        return None

    def touch(self) -> None:
        """Mark the store as changed."""
        self.modified_at = now_utc_iso()


def create_long_term_record(
    content: str,
    *,
    kind: LongTermRecordKind = LongTermRecordKind.NOTE,
    source_ids: list[str] | None = None,
    confidence: float = 0.0,
    metadata: dict[str, Any] | None = None,
) -> LongTermRecord:
    """Create a consolidated long-term memory record."""
    return LongTermRecord(
        kind=kind,
        content=content,
        source_ids=list(source_ids or []),
        confidence=confidence,
        metadata=dict(metadata or {}),
    )


def create_long_term_store_trace(
    *,
    accepted: list[LongTermRecord] | None = None,
    rejected: list[dict[str, Any]] | None = None,
    notes: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> LongTermStoreTrace:
    """Create an operator-visible long-term store trace."""
    return LongTermStoreTrace(
        accepted=list(accepted or []),
        rejected=list(rejected or []),
        notes=list(notes or []),
        metadata=dict(metadata or {}),
    )


def create_long_term_store(
    *,
    records: list[LongTermRecord] | None = None,
    metadata: dict[str, Any] | None = None,
) -> LongTermStore:
    """Create an inert long-term memory store."""
    return LongTermStore(records=list(records or []), metadata=dict(metadata or {}))
