from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4


SEED_HISTORY_VERSION = "0.1.0"


def now_utc_iso() -> str:
    return datetime.now(UTC).isoformat()


class SeedStatus(str, Enum):
    ACTIVE = "active"
    DORMANT = "dormant"
    RESOLVED = "resolved"
    FAILED = "failed"
    UNKNOWN = "unknown"


class SeedKind(str, Enum):
    MEMORY = "memory"
    REFLECTION = "reflection"
    RELATIONSHIP = "relationship"
    WELLBEING = "wellbeing"
    CUSTOM = "custom"


@dataclass(slots=True)
class SeedRecord:
    record_id: str = field(default_factory=lambda: str(uuid4()))
    subject: str = ""
    kind: SeedKind = SeedKind.CUSTOM
    status: SeedStatus = SeedStatus.UNKNOWN
    source: str | None = None
    confidence: float = 0.0
    reason: str = ""
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class SeedHistory:
    history_id: str = field(default_factory=lambda: str(uuid4()))
    records: list[SeedRecord] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "history_id": self.history_id,
            "record_count": len(self.records),
            "created_at": self.created_at,
            "metadata": dict(self.metadata),
        }

    def append(self, record: SeedRecord) -> SeedRecord:
        self.records.append(record)
        return record

    def by_kind(self, kind: SeedKind) -> list[SeedRecord]:
        return [record for record in self.records if record.kind == kind]

    def by_status(self, status: SeedStatus) -> list[SeedRecord]:
        return [record for record in self.records if record.status == status]

    def by_source(self, source: str) -> list[SeedRecord]:
        return [record for record in self.records if record.source == source]


@dataclass(slots=True)
class SeedSurface:
    surface_id: str = field(default_factory=lambda: str(uuid4()))
    history: SeedHistory = field(default_factory=SeedHistory)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "surface_id": self.surface_id,
            "history": self.history.as_dict(),
            "metadata": dict(self.metadata),
        }

    def observe(self, record: SeedRecord) -> SeedRecord:
        return self.history.append(record)

    def snapshot(self) -> dict[str, Any]:
        return self.as_dict()


def create_seed_record(
    subject: str,
    *,
    kind: SeedKind = SeedKind.CUSTOM,
    status: SeedStatus = SeedStatus.UNKNOWN,
    source: str | None = None,
    confidence: float = 0.0,
    reason: str = "",
    metadata: dict[str, Any] | None = None,
) -> SeedRecord:
    return SeedRecord(
        subject=subject,
        kind=kind,
        status=status,
        source=source,
        confidence=confidence,
        reason=reason,
        metadata=dict(metadata or {}),
    )


def create_seed_history(
    *,
    records: list[SeedRecord] | None = None,
    metadata: dict[str, Any] | None = None,
) -> SeedHistory:
    history = SeedHistory(metadata=dict(metadata or {}))
    for record in records or []:
        history.append(record)
    return history


def create_seed_surface(
    *,
    history: SeedHistory | None = None,
    metadata: dict[str, Any] | None = None,
) -> SeedSurface:
    return SeedSurface(
        history=history or SeedHistory(),
        metadata=dict(metadata or {}),
    )
