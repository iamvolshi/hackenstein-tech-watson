"""
Circulation history primitives for ARCHEngine.

Histories preserve chronological records from circulation events. They do not
assign meaning, decide behavior, authorize action, train models, perform replay,
or mutate archives.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4


CIRCULATION_HISTORY_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for circulation history records."""
    return datetime.now(UTC).isoformat()


class HistoryRecordKind(str, Enum):
    """Kinds of chronological circulation history records."""

    TRUST_SHIFT = "trust_shift"
    SEED_ACTIVATION = "seed_activation"
    CUSTOM = "custom"


@dataclass(slots=True)
class HistoryRecord:
    """Base chronological history record."""

    record_id: str = field(default_factory=lambda: str(uuid4()))
    kind: HistoryRecordKind = HistoryRecordKind.CUSTOM
    subject: str = ""
    source_id: str | None = None
    sequence: int = 0
    payload: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=now_utc_iso)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable history record."""
        return asdict(self)


@dataclass(slots=True)
class TrustHistoryRecord(HistoryRecord):
    """Chronological record of a trust shift."""

    kind: HistoryRecordKind = HistoryRecordKind.TRUST_SHIFT


@dataclass(slots=True)
class SeedHistoryRecord(HistoryRecord):
    """Chronological record of a seed activation."""

    kind: HistoryRecordKind = HistoryRecordKind.SEED_ACTIVATION


@dataclass(slots=True)
class TrustHistory:
    """Chronological trust history.

    This preserves confidence changes over time. It does not decide trust.
    """

    history_id: str = field(default_factory=lambda: str(uuid4()))
    records: list[TrustHistoryRecord] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable trust history summary."""
        return {
            "history_id": self.history_id,
            "record_count": len(self.records),
            "created_at": self.created_at,
            "metadata": dict(self.metadata),
        }

    def append(self, record: TrustHistoryRecord) -> TrustHistoryRecord:
        """Append a trust history record without interpreting it."""
        record.sequence = len(self.records) + 1 if record.sequence == 0 else record.sequence
        self.records.append(record)
        return record


@dataclass(slots=True)
class SeedHistory:
    """Chronological seed activation history.

    This preserves future-thought activations over time. It does not decide what
    deserves future thought.
    """

    history_id: str = field(default_factory=lambda: str(uuid4()))
    records: list[SeedHistoryRecord] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable seed history summary."""
        return {
            "history_id": self.history_id,
            "record_count": len(self.records),
            "created_at": self.created_at,
            "metadata": dict(self.metadata),
        }

    def append(self, record: SeedHistoryRecord) -> SeedHistoryRecord:
        """Append a seed history record without interpreting it."""
        record.sequence = len(self.records) + 1 if record.sequence == 0 else record.sequence
        self.records.append(record)
        return record


def create_trust_history_record(
    subject: str,
    *,
    source_id: str | None = None,
    sequence: int = 0,
    payload: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> TrustHistoryRecord:
    """Create a chronological trust history record."""
    return TrustHistoryRecord(
        subject=subject,
        source_id=source_id,
        sequence=sequence,
        payload=dict(payload or {}),
        metadata=dict(metadata or {}),
    )


def create_seed_history_record(
    subject: str,
    *,
    source_id: str | None = None,
    sequence: int = 0,
    payload: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> SeedHistoryRecord:
    """Create a chronological seed history record."""
    return SeedHistoryRecord(
        subject=subject,
        source_id=source_id,
        sequence=sequence,
        payload=dict(payload or {}),
        metadata=dict(metadata or {}),
    )


def create_trust_history(
    *,
    records: list[TrustHistoryRecord] | None = None,
    metadata: dict[str, Any] | None = None,
) -> TrustHistory:
    """Create a chronological trust history."""
    history = TrustHistory(metadata=dict(metadata or {}))
    for record in records or []:
        history.append(record)
    return history


def create_seed_history(
    *,
    records: list[SeedHistoryRecord] | None = None,
    metadata: dict[str, Any] | None = None,
) -> SeedHistory:
    """Create a chronological seed history."""
    history = SeedHistory(metadata=dict(metadata or {}))
    for record in records or []:
        history.append(record)
    return history
