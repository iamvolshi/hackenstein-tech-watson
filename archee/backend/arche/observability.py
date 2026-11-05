"""
Observability primitives for ARCHEngine.

Observability records what the machine and its organs report about themselves.

It does not decide behavior, authorize action, mutate state, route cognition,
write archives, or assign meaning. Observation grants no authority.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4


OBSERVABILITY_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for observability records."""
    return datetime.now(UTC).isoformat()


class ObservationSeverity(str, Enum):
    """Severity for operator-visible observations."""

    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class ObservationKind(str, Enum):
    """Kinds of observations emitted by infrastructure or organs."""

    METRIC = "metric"
    EVENT = "event"
    STATE = "state"
    WARNING = "warning"
    ERROR = "error"
    TRACE = "trace"
    CUSTOM = "custom"


@dataclass(slots=True)
class ObservationRecord:
    """One timestamped observation."""

    observation_id: str = field(default_factory=lambda: str(uuid4()))
    source: str = ""
    kind: ObservationKind = ObservationKind.CUSTOM
    severity: ObservationSeverity = ObservationSeverity.INFO
    message: str = ""
    value: Any | None = None
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable observation snapshot."""
        return asdict(self)


@dataclass(slots=True)
class DiagnosticEvent:
    """Diagnostic event grouping one or more observations."""

    diagnostic_id: str = field(default_factory=lambda: str(uuid4()))
    source: str = ""
    summary: str = ""
    observations: list[ObservationRecord] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable diagnostic event snapshot."""
        return asdict(self)

    def add_observation(self, observation: ObservationRecord) -> ObservationRecord:
        """Append an observation without deciding on it."""
        self.observations.append(observation)
        return observation


@dataclass(slots=True)
class DiagnosticTrace:
    """Operator-visible diagnostic trace."""

    trace_id: str = field(default_factory=lambda: str(uuid4()))
    subject: str = ""
    events: list[DiagnosticEvent] = field(default_factory=list)
    observations: list[ObservationRecord] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_utc_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable diagnostic trace snapshot."""
        return asdict(self)

    def add_event(self, event: DiagnosticEvent) -> DiagnosticEvent:
        """Append a diagnostic event without assigning authority."""
        self.events.append(event)
        return event

    def add_observation(self, observation: ObservationRecord) -> ObservationRecord:
        """Append an observation without assigning authority."""
        self.observations.append(observation)
        return observation


@dataclass(slots=True)
class ObservabilitySurface:
    """Inert observability boundary."""

    surface_id: str = field(default_factory=lambda: str(uuid4()))
    observations: list[ObservationRecord] = field(default_factory=list)
    events: list[DiagnosticEvent] = field(default_factory=list)
    traces: list[DiagnosticTrace] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable surface snapshot."""
        return {
            "surface_id": self.surface_id,
            "observation_count": len(self.observations),
            "event_count": len(self.events),
            "trace_count": len(self.traces),
            "metadata": dict(self.metadata),
        }

    def record(
        self,
        source: str,
        message: str,
        *,
        kind: ObservationKind = ObservationKind.CUSTOM,
        severity: ObservationSeverity = ObservationSeverity.INFO,
        value: Any | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ObservationRecord:
        """Record one observation."""
        observation = ObservationRecord(
            source=source,
            kind=kind,
            severity=severity,
            message=message,
            value=value,
            metadata=dict(metadata or {}),
        )
        self.observations.append(observation)
        return observation

    def warning(
        self,
        source: str,
        message: str,
        *,
        metadata: dict[str, Any] | None = None,
    ) -> ObservationRecord:
        """Record a warning observation."""
        return self.record(
            source,
            message,
            kind=ObservationKind.WARNING,
            severity=ObservationSeverity.WARNING,
            metadata=metadata,
        )

    def error(
        self,
        source: str,
        message: str,
        *,
        metadata: dict[str, Any] | None = None,
    ) -> ObservationRecord:
        """Record an error observation."""
        return self.record(
            source,
            message,
            kind=ObservationKind.ERROR,
            severity=ObservationSeverity.ERROR,
            metadata=metadata,
        )

    def diagnostic(
        self,
        source: str,
        summary: str,
        *,
        observations: list[ObservationRecord] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> DiagnosticEvent:
        """Record a diagnostic event."""
        event = DiagnosticEvent(
            source=source,
            summary=summary,
            observations=list(observations or []),
            metadata=dict(metadata or {}),
        )
        self.events.append(event)
        return event

    def trace(
        self,
        subject: str,
        *,
        events: list[DiagnosticEvent] | None = None,
        observations: list[ObservationRecord] | None = None,
        notes: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> DiagnosticTrace:
        """Create an operator-visible diagnostic trace."""
        trace = DiagnosticTrace(
            subject=subject,
            events=list(events or []),
            observations=list(observations or []),
            notes=list(notes or []),
            metadata=dict(metadata or {}),
        )
        self.traces.append(trace)
        return trace

    def get_observations(self) -> list[dict[str, Any]]:
        """Return observations for operator-visible diagnostics."""
        return [observation.as_dict() for observation in self.observations]

    def get_events(self) -> list[dict[str, Any]]:
        """Return diagnostic events for operator-visible diagnostics."""
        return [event.as_dict() for event in self.events]

    def get_traces(self) -> list[dict[str, Any]]:
        """Return diagnostic traces for operator-visible diagnostics."""
        return [trace.as_dict() for trace in self.traces]


def create_observation_record(
    source: str,
    message: str,
    *,
    kind: ObservationKind = ObservationKind.CUSTOM,
    severity: ObservationSeverity = ObservationSeverity.INFO,
    value: Any | None = None,
    metadata: dict[str, Any] | None = None,
) -> ObservationRecord:
    """Create an observation record without storing it."""
    return ObservationRecord(
        source=source,
        kind=kind,
        severity=severity,
        message=message,
        value=value,
        metadata=dict(metadata or {}),
    )


def create_observability_surface(
    *,
    metadata: dict[str, Any] | None = None,
) -> ObservabilitySurface:
    """Create an inert observability surface."""
    return ObservabilitySurface(metadata=dict(metadata or {}))
