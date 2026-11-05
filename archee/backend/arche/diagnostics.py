"""
Diagnostics and observability primitives for ARCHEngine.

Diagnostics preserve visible patterns for operators and trainers. They do not
decide behavior, assign meaning, authorize action, execute effects, train
models, or mutate archives.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4


DIAGNOSTICS_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for diagnostic records."""
    return datetime.now(UTC).isoformat()


class DiagnosticLevel(str, Enum):
    """Severity level for an operator-visible diagnostic record."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"
    UNKNOWN = "unknown"


class DiagnosticSource(str, Enum):
    """Diagnostic source category."""

    CAPABILITY = "capability"
    ADAPTER = "adapter"
    TOOL_SECURITY = "tool_security"
    EXECUTION = "execution"
    OUTCOME = "outcome"
    REPLAY = "replay"
    TRUST = "trust"
    SEED = "seed"
    CUSTOM = "custom"


@dataclass(slots=True)
class DiagnosticRecord:
    """One operator-visible diagnostic observation."""

    record_id: str = field(default_factory=lambda: str(uuid4()))
    subject: str = ""
    level: DiagnosticLevel = DiagnosticLevel.INFO
    source: DiagnosticSource = DiagnosticSource.CUSTOM
    source_id: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=now_utc_iso)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable diagnostic record."""
        return asdict(self)


@dataclass(slots=True)
class DiagnosticHistory:
    """Chronological diagnostic history."""

    history_id: str = field(default_factory=lambda: str(uuid4()))
    records: list[DiagnosticRecord] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable diagnostic history summary."""
        return {
            "history_id": self.history_id,
            "record_count": len(self.records),
            "created_at": self.created_at,
            "metadata": dict(self.metadata),
        }

    def append(self, record: DiagnosticRecord) -> DiagnosticRecord:
        """Append a diagnostic record without interpreting or acting on it."""
        self.records.append(record)
        return record

    def by_level(self, level: DiagnosticLevel) -> list[DiagnosticRecord]:
        """Return records matching one diagnostic level."""
        return [record for record in self.records if record.level == level]

    def by_source(self, source: DiagnosticSource) -> list[DiagnosticRecord]:
        """Return records matching one diagnostic source."""
        return [record for record in self.records if record.source == source]


@dataclass(slots=True)
class StatisticsSurface:
    """Read-only statistics summary over diagnostic records."""

    surface_id: str = field(default_factory=lambda: str(uuid4()))
    metadata: dict[str, Any] = field(default_factory=dict)

    def summarize(self, records: list[DiagnosticRecord]) -> dict[str, Any]:
        """Summarize records without deciding or acting on them."""
        levels = Counter(record.level.value for record in records)
        sources = Counter(record.source.value for record in records)
        return {
            "record_count": len(records),
            "levels": dict(levels),
            "sources": dict(sources),
            "metadata": dict(self.metadata),
        }


@dataclass(slots=True)
class ObservabilitySurface:
    """Operator-facing observability snapshot surface."""

    surface_id: str = field(default_factory=lambda: str(uuid4()))
    history: DiagnosticHistory = field(default_factory=DiagnosticHistory)
    statistics: StatisticsSurface = field(default_factory=StatisticsSurface)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable observability snapshot."""
        return {
            "surface_id": self.surface_id,
            "history": self.history.as_dict(),
            "statistics": self.statistics.summarize(self.history.records),
            "metadata": dict(self.metadata),
        }

    def observe(self, record: DiagnosticRecord) -> DiagnosticRecord:
        """Record an observation without deciding or acting on it."""
        return self.history.append(record)

    def snapshot(self) -> dict[str, Any]:
        """Return an operator-visible summary snapshot."""
        return self.as_dict()


def create_diagnostic_record(
    subject: str,
    *,
    level: DiagnosticLevel = DiagnosticLevel.INFO,
    source: DiagnosticSource = DiagnosticSource.CUSTOM,
    source_id: str | None = None,
    payload: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> DiagnosticRecord:
    """Create a diagnostic record."""
    return DiagnosticRecord(
        subject=subject,
        level=level,
        source=source,
        source_id=source_id,
        payload=dict(payload or {}),
        metadata=dict(metadata or {}),
    )


def create_diagnostic_history(
    *,
    records: list[DiagnosticRecord] | None = None,
    metadata: dict[str, Any] | None = None,
) -> DiagnosticHistory:
    """Create a diagnostic history."""
    history = DiagnosticHistory(metadata=dict(metadata or {}))
    for record in records or []:
        history.append(record)
    return history


def create_statistics_surface(
    *,
    metadata: dict[str, Any] | None = None,
) -> StatisticsSurface:
    """Create a statistics surface."""
    return StatisticsSurface(metadata=dict(metadata or {}))


def create_observability_surface(
    *,
    history: DiagnosticHistory | None = None,
    statistics: StatisticsSurface | None = None,
    metadata: dict[str, Any] | None = None,
) -> ObservabilitySurface:
    """Create an operator-facing observability surface."""
    return ObservabilitySurface(
        history=history or DiagnosticHistory(),
        statistics=statistics or StatisticsSurface(),
        metadata=dict(metadata or {}),
    )
