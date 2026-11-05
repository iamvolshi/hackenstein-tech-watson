"""
Statistics history primitives for ARCHEngine.

Statistics history preserves visible patterns and trends over time. It does not
assign meaning, decide behavior, authorize action, execute effects, train
models, or mutate archives.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4


STATISTICS_HISTORY_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for statistics-history records."""
    return datetime.now(UTC).isoformat()


class PatternKind(str, Enum):
    """Kinds of visible statistical patterns."""

    FREQUENCY = "frequency"
    CO_OCCURRENCE = "co_occurrence"
    THRESHOLD = "threshold"
    ANOMALY = "anomaly"
    CUSTOM = "custom"


class TrendDirection(str, Enum):
    """Observed statistical trend direction."""

    RISING = "rising"
    FALLING = "falling"
    STABLE = "stable"
    VOLATILE = "volatile"
    UNKNOWN = "unknown"


@dataclass(slots=True)
class PatternRecord:
    """One observed statistical pattern.

    Pattern records describe what is visible. They do not explain why it matters
    or prescribe what behavior should do next.
    """

    pattern_id: str = field(default_factory=lambda: str(uuid4()))
    subject: str = ""
    kind: PatternKind = PatternKind.CUSTOM
    value: float | int | str | None = None
    count: int = 0
    evidence_ids: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable pattern record."""
        return asdict(self)


@dataclass(slots=True)
class TrendRecord:
    """One observed statistical trend over a window."""

    trend_id: str = field(default_factory=lambda: str(uuid4()))
    subject: str = ""
    direction: TrendDirection = TrendDirection.UNKNOWN
    window: str = ""
    start_value: float | int | None = None
    end_value: float | int | None = None
    evidence_ids: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable trend record."""
        return asdict(self)


@dataclass(slots=True)
class StatisticsHistory:
    """Chronological statistics history."""

    history_id: str = field(default_factory=lambda: str(uuid4()))
    patterns: list[PatternRecord] = field(default_factory=list)
    trends: list[TrendRecord] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable statistics-history summary."""
        return {
            "history_id": self.history_id,
            "pattern_count": len(self.patterns),
            "trend_count": len(self.trends),
            "created_at": self.created_at,
            "metadata": dict(self.metadata),
        }

    def append_pattern(self, pattern: PatternRecord) -> PatternRecord:
        """Append a pattern without interpreting or acting on it."""
        self.patterns.append(pattern)
        return pattern

    def append_trend(self, trend: TrendRecord) -> TrendRecord:
        """Append a trend without interpreting or acting on it."""
        self.trends.append(trend)
        return trend

    def patterns_by_kind(self, kind: PatternKind) -> list[PatternRecord]:
        """Return pattern records matching one pattern kind."""
        return [pattern for pattern in self.patterns if pattern.kind == kind]

    def trends_by_direction(self, direction: TrendDirection) -> list[TrendRecord]:
        """Return trend records matching one trend direction."""
        return [trend for trend in self.trends if trend.direction == direction]


@dataclass(slots=True)
class StatisticsHistorySurface:
    """Passive surface for preserving statistics over time."""

    surface_id: str = field(default_factory=lambda: str(uuid4()))
    history: StatisticsHistory = field(default_factory=StatisticsHistory)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable statistics-history surface snapshot."""
        return {
            "surface_id": self.surface_id,
            "history": self.history.as_dict(),
            "metadata": dict(self.metadata),
        }

    def observe_pattern(self, pattern: PatternRecord) -> PatternRecord:
        """Record a pattern without assigning meaning or deciding behavior."""
        return self.history.append_pattern(pattern)

    def observe_trend(self, trend: TrendRecord) -> TrendRecord:
        """Record a trend without assigning meaning or deciding behavior."""
        return self.history.append_trend(trend)

    def snapshot(self) -> dict[str, Any]:
        """Return an operator-visible statistics-history summary."""
        return self.as_dict()


def create_pattern_record(
    subject: str,
    *,
    kind: PatternKind = PatternKind.CUSTOM,
    value: float | int | str | None = None,
    count: int = 0,
    evidence_ids: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> PatternRecord:
    """Create a passive pattern record."""
    return PatternRecord(
        subject=subject,
        kind=kind,
        value=value,
        count=count,
        evidence_ids=list(evidence_ids or []),
        metadata=dict(metadata or {}),
    )


def create_trend_record(
    subject: str,
    *,
    direction: TrendDirection = TrendDirection.UNKNOWN,
    window: str = "",
    start_value: float | int | None = None,
    end_value: float | int | None = None,
    evidence_ids: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> TrendRecord:
    """Create a passive trend record."""
    return TrendRecord(
        subject=subject,
        direction=direction,
        window=window,
        start_value=start_value,
        end_value=end_value,
        evidence_ids=list(evidence_ids or []),
        metadata=dict(metadata or {}),
    )


def create_statistics_history(
    *,
    patterns: list[PatternRecord] | None = None,
    trends: list[TrendRecord] | None = None,
    metadata: dict[str, Any] | None = None,
) -> StatisticsHistory:
    """Create a chronological statistics history."""
    history = StatisticsHistory(metadata=dict(metadata or {}))
    for pattern in patterns or []:
        history.append_pattern(pattern)
    for trend in trends or []:
        history.append_trend(trend)
    return history


def create_statistics_history_surface(
    *,
    history: StatisticsHistory | None = None,
    metadata: dict[str, Any] | None = None,
) -> StatisticsHistorySurface:
    """Create a passive statistics-history surface."""
    return StatisticsHistorySurface(
        history=history or StatisticsHistory(),
        metadata=dict(metadata or {}),
    )
