"""
Circulation event records for ARCHEngine.

These records describe what occurred across the capability, adapter,
permission, execution, and outcome chain. They do not decide behavior, publish
themselves, perform replay, train models, infer meaning, or execute effects.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any
from uuid import uuid4


CIRCULATION_EVENTS_VERSION = "0.1.0"


def now_utc_iso() -> str:
    """Return an ISO timestamp for circulation event records."""
    return datetime.now(UTC).isoformat()


class CirculationEventType(str, Enum):
    """Event types for the right-side connective spine."""

    CAPABILITY_REQUESTED = "capability.requested"
    CAPABILITY_RESOLVED = "capability.resolved"
    ADAPTER_SELECTED = "adapter.selected"
    PERMISSION_REVIEWED = "permission.reviewed"
    EXECUTION_ATTEMPTED = "execution.attempted"
    OUTCOME_OBSERVED = "outcome.observed"


@dataclass(slots=True)
class CirculationEvent:
    """Base inert event record for connective circulation."""

    event_type: CirculationEventType
    event_id: str = field(default_factory=lambda: str(uuid4()))
    subject: str = ""
    source_id: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=now_utc_iso)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable event snapshot."""
        return asdict(self)


@dataclass(slots=True)
class CapabilityRequestedEvent(CirculationEvent):
    """Record that behavior requested a capability."""

    event_type: CirculationEventType = CirculationEventType.CAPABILITY_REQUESTED


@dataclass(slots=True)
class CapabilityResolvedEvent(CirculationEvent):
    """Record that a capability request was resolved."""

    event_type: CirculationEventType = CirculationEventType.CAPABILITY_RESOLVED


@dataclass(slots=True)
class AdapterSelectedEvent(CirculationEvent):
    """Record that an adapter translation boundary was selected."""

    event_type: CirculationEventType = CirculationEventType.ADAPTER_SELECTED


@dataclass(slots=True)
class PermissionReviewedEvent(CirculationEvent):
    """Record that permission was reviewed for a request."""

    event_type: CirculationEventType = CirculationEventType.PERMISSION_REVIEWED


@dataclass(slots=True)
class ExecutionAttemptedEvent(CirculationEvent):
    """Record that an execution attempt was recorded."""

    event_type: CirculationEventType = CirculationEventType.EXECUTION_ATTEMPTED


@dataclass(slots=True)
class OutcomeObservedEvent(CirculationEvent):
    """Record that an outcome was observed."""

    event_type: CirculationEventType = CirculationEventType.OUTCOME_OBSERVED


def create_capability_requested_event(
    subject: str,
    *,
    source_id: str | None = None,
    payload: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> CapabilityRequestedEvent:
    """Create an inert capability-requested event."""
    return CapabilityRequestedEvent(
        subject=subject,
        source_id=source_id,
        payload=dict(payload or {}),
        metadata=dict(metadata or {}),
    )


def create_capability_resolved_event(
    subject: str,
    *,
    source_id: str | None = None,
    payload: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> CapabilityResolvedEvent:
    """Create an inert capability-resolved event."""
    return CapabilityResolvedEvent(
        subject=subject,
        source_id=source_id,
        payload=dict(payload or {}),
        metadata=dict(metadata or {}),
    )


def create_adapter_selected_event(
    subject: str,
    *,
    source_id: str | None = None,
    payload: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> AdapterSelectedEvent:
    """Create an inert adapter-selected event."""
    return AdapterSelectedEvent(
        subject=subject,
        source_id=source_id,
        payload=dict(payload or {}),
        metadata=dict(metadata or {}),
    )


def create_permission_reviewed_event(
    subject: str,
    *,
    source_id: str | None = None,
    payload: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> PermissionReviewedEvent:
    """Create an inert permission-reviewed event."""
    return PermissionReviewedEvent(
        subject=subject,
        source_id=source_id,
        payload=dict(payload or {}),
        metadata=dict(metadata or {}),
    )


def create_execution_attempted_event(
    subject: str,
    *,
    source_id: str | None = None,
    payload: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> ExecutionAttemptedEvent:
    """Create an inert execution-attempted event."""
    return ExecutionAttemptedEvent(
        subject=subject,
        source_id=source_id,
        payload=dict(payload or {}),
        metadata=dict(metadata or {}),
    )


def create_outcome_observed_event(
    subject: str,
    *,
    source_id: str | None = None,
    payload: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> OutcomeObservedEvent:
    """Create an inert outcome-observed event."""
    return OutcomeObservedEvent(
        subject=subject,
        source_id=source_id,
        payload=dict(payload or {}),
        metadata=dict(metadata or {}),
    )
