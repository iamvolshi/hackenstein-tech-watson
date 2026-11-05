"""
Trainer replay primitives for ARCHEngine.

Trainer replay presents ordered event-stream records for review. It does not
assign meaning, train models, reconstruct memory, decide behavior, authorize
action, or mutate archives.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from .event_stream import EventStream, ReplayCursor, StreamEvent, StreamEventKind


TRAINER_REPLAY_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for trainer-replay records."""
    return datetime.now(UTC).isoformat()


@dataclass(slots=True)
class TrainerReplayRecord:
    """One chronological record prepared for trainer review."""

    record_id: str = field(default_factory=lambda: str(uuid4()))
    sequence: int = 0
    event_id: str | None = None
    kind: StreamEventKind = StreamEventKind.CUSTOM
    subject: str = ""
    source: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=now_utc_iso)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable trainer replay record."""
        return asdict(self)


@dataclass(slots=True)
class ReplayTrace:
    """Operator-visible trace of a trainer replay pass."""

    trace_id: str = field(default_factory=lambda: str(uuid4()))
    cursor: ReplayCursor | None = None
    records: list[TrainerReplayRecord] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable replay trace."""
        return asdict(self)


@dataclass(slots=True)
class OutcomeHistory:
    """Chronological outcome-oriented history.

    This is observation only. Meaning and lessons belong elsewhere.
    """

    history_id: str = field(default_factory=lambda: str(uuid4()))
    records: list[TrainerReplayRecord] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable outcome history summary."""
        return {
            "history_id": self.history_id,
            "record_count": len(self.records),
            "created_at": self.created_at,
            "metadata": dict(self.metadata),
        }

    def append(self, record: TrainerReplayRecord) -> TrainerReplayRecord:
        """Append a replay record without interpreting it."""
        self.records.append(record)
        return record


@dataclass(slots=True)
class TrainerReplay:
    """Chronological trainer-facing replay surface."""

    replay_id: str = field(default_factory=lambda: str(uuid4()))
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable trainer replay surface snapshot."""
        return asdict(self)

    def record_from_event(self, event: StreamEvent) -> TrainerReplayRecord:
        """Create a trainer replay record from one stream event."""
        return TrainerReplayRecord(
            sequence=event.sequence,
            event_id=event.event_id,
            kind=event.kind,
            subject=event.subject,
            source=event.source,
            payload=dict(event.payload),
            metadata=dict(event.metadata),
        )

    def replay(
        self,
        stream: EventStream,
        *,
        cursor: ReplayCursor | None = None,
        kind: StreamEventKind | None = None,
        source: str | None = None,
        limit: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ReplayTrace:
        """Prepare stream events for trainer review without interpreting them."""
        events = stream.replay(cursor=cursor, kind=kind, source=source, limit=limit)
        records = [self.record_from_event(event) for event in events]
        return ReplayTrace(
            cursor=cursor,
            records=records,
            metadata=dict(metadata or {}),
        )

    def outcome_history(
        self,
        stream: EventStream,
        *,
        cursor: ReplayCursor | None = None,
        limit: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> OutcomeHistory:
        """Create a chronological history of outcome events."""
        trace = self.replay(
            stream,
            cursor=cursor,
            kind=StreamEventKind.OUTCOME,
            limit=limit,
        )
        return OutcomeHistory(
            records=list(trace.records),
            metadata=dict(metadata or {}),
        )


def create_trainer_replay(*, metadata: dict[str, Any] | None = None) -> TrainerReplay:
    """Create a chronological trainer replay surface."""
    return TrainerReplay(metadata=dict(metadata or {}))


def create_trainer_replay_record(
    *,
    sequence: int = 0,
    event_id: str | None = None,
    kind: StreamEventKind = StreamEventKind.CUSTOM,
    subject: str = "",
    source: str | None = None,
    payload: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> TrainerReplayRecord:
    """Create a standalone trainer replay record."""
    return TrainerReplayRecord(
        sequence=sequence,
        event_id=event_id,
        kind=kind,
        subject=subject,
        source=source,
        payload=dict(payload or {}),
        metadata=dict(metadata or {}),
    )


def create_outcome_history(
    *,
    records: list[TrainerReplayRecord] | None = None,
    metadata: dict[str, Any] | None = None,
) -> OutcomeHistory:
    """Create a chronological outcome history."""
    return OutcomeHistory(
        records=list(records or []),
        metadata=dict(metadata or {}),
    )
