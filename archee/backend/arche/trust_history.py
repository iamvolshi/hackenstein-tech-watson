from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4


TRUST_HISTORY_VERSION = "0.1.0"


def now_utc_iso() -> str:
    return datetime.now(UTC).isoformat()


class TrustStatus(str, Enum):
    IMPROVED = "improved"
    DEGRADED = "degraded"
    REPAIRED = "repaired"
    RECOVERED = "recovered"
    STABLE = "stable"
    UNKNOWN = "unknown"


@dataclass(slots=True)
class TrustRecord:
    record_id: str = field(default_factory=lambda: str(uuid4()))
    subject: str = ""
    source: str | None = None
    route: str | None = None
    confidence: float = 0.0
    status: TrustStatus = TrustStatus.UNKNOWN
    reason: str = ""
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class TrustHistory:
    history_id: str = field(default_factory=lambda: str(uuid4()))
    records: list[TrustRecord] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "history_id": self.history_id,
            "record_count": len(self.records),
            "created_at": self.created_at,
            "metadata": dict(self.metadata),
        }

    def append(self, record: TrustRecord) -> TrustRecord:
        self.records.append(record)
        return record

    def by_source(self, source: str) -> list[TrustRecord]:
        return [record for record in self.records if record.source == source]

    def by_route(self, route: str) -> list[TrustRecord]:
        return [record for record in self.records if record.route == route]

    def by_status(self, status: TrustStatus) -> list[TrustRecord]:
        return [record for record in self.records if record.status == status]


@dataclass(slots=True)
class TrustSurface:
    surface_id: str = field(default_factory=lambda: str(uuid4()))
    history: TrustHistory = field(default_factory=TrustHistory)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "surface_id": self.surface_id,
            "history": self.history.as_dict(),
            "metadata": dict(self.metadata),
        }

    def observe(self, record: TrustRecord) -> TrustRecord:
        return self.history.append(record)

    def snapshot(self) -> dict[str, Any]:
        return self.as_dict()


def create_trust_record(
    subject: str,
    *,
    source: str | None = None,
    route: str | None = None,
    confidence: float = 0.0,
    status: TrustStatus = TrustStatus.UNKNOWN,
    reason: str = "",
    metadata: dict[str, Any] | None = None,
) -> TrustRecord:
    return TrustRecord(
        subject=subject,
        source=source,
        route=route,
        confidence=confidence,
        status=status,
        reason=reason,
        metadata=dict(metadata or {}),
    )


def create_trust_history(
    *,
    records: list[TrustRecord] | None = None,
    metadata: dict[str, Any] | None = None,
) -> TrustHistory:
    history = TrustHistory(metadata=dict(metadata or {}))
    for record in records or []:
        history.append(record)
    return history


def create_trust_surface(
    *,
    history: TrustHistory | None = None,
    metadata: dict[str, Any] | None = None,
) -> TrustSurface:
    return TrustSurface(
        history=history or TrustHistory(),
        metadata=dict(metadata or {}),
    )
