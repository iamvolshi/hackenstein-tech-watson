"""Tempus-domain lifecycle operations.

Pure functions: they never mutate. Each operation returns a new immutable
object and validates its result. No I/O, no storage, no timestamps generated
by the engine (any caller-supplied timestamps on provenance data never
participate in identity derivation).
"""

from __future__ import annotations

import math
from copy import deepcopy
from datetime import UTC, datetime
from typing import Any

from erie.tempus.exceptions import (
    CanonicalizationError,
    InvalidIntervalError,
    TimelineIdentityError,
    TimelineValidationError,
)
from erie.tempus.identity import (
    canonical_event_id,
    event_id,
)
from erie.tempus.models import (
    CanonicalTimelineEvent,
    ChronosPhase,
    EventInterval,
    EventTimestamp,
    TemporalConfidence,
    TemporalEventType,
    TemporalPhase,
    TemporalResolution,
    TimelineEvent,
    TimelineProvenance,
    TimestampAuthority,
)
from erie.tempus.ordering import OrderDirection, OrderingResult
from erie.tempus.validation import (
    validate_canonical_timeline_event,
    validate_event_interval,
    validate_event_timestamp,
    validate_timeline_event,
    validate_timeline_provenance,
)

__all__ = [
    "attach_interval",
    "attach_provenance",
    "attach_temporal_confidence",
    "attach_timestamp",
    "canonicalize_timeline_event",
    "create_event",
    "create_event_identity",
    "normalize_timestamp",
    "order_events",
    "resolve_event",
    "reverse_event",
]


def create_event_identity(
    event_type: TemporalEventType,
    source_ref: str,
    ts: EventTimestamp,
) -> str:
    """Compute the deterministic ``event_id`` for a timeline event."""
    try:
        return event_id(event_type, source_ref, ts)
    except ValueError as exc:
        raise TimelineIdentityError(str(exc)) from exc


def create_event(
    event_type: TemporalEventType,
    source_ref: str,
    timestamp: EventTimestamp,
    *,
    phase: TemporalPhase = TemporalPhase.SPECIALIST_EXECUTION,
    chronos_phase: ChronosPhase = ChronosPhase.NOT_REQUESTED,
    status: str = "recorded",
    specialist: str | None = None,
    detail: str = "",
    interval: EventInterval | None = None,
    metadata: dict[str, Any] | None = None,
    provenance: TimelineProvenance | None = None,
    temporal_confidence: TemporalConfidence | None = None,
) -> TimelineEvent:
    """Create a deterministic :class:`TimelineEvent`.

    ``event_id`` is derived from event_type + source_ref + normalized
    timestamp_key (never a UUID, timestamp-of-creation, or storage id).
    """
    if timestamp is None:
        raise TimelineValidationError("Timestamp must not be None when creating a timeline event.")

    ts_result = validate_event_timestamp(timestamp)
    if not ts_result.valid:
        raise TimelineValidationError(
            "; ".join(i.message for i in ts_result.issues)
        )

    eid = event_id(event_type, source_ref, timestamp)

    event = TimelineEvent(
        event_id=eid,
        source_ref=source_ref,
        event_type=event_type,
        timestamp=timestamp,
        phase=phase,
        chronos_phase=chronos_phase,
        interval=interval,
        temporal_confidence=temporal_confidence,
        status=status,
        specialist=specialist,
        detail=detail,
        metadata=deepcopy(metadata if metadata is not None else {}),
        provenance=deepcopy(provenance),
    )

    result = validate_timeline_event(event)
    if not result.valid:
        raise TimelineValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return event


def attach_timestamp(
    event: TimelineEvent,
    timestamp: EventTimestamp,
) -> TimelineEvent:
    """Return a new :class:`TimelineEvent` with an updated timestamp (immutable).

    The ``event_id`` is recomputed because the timestamp_key is part of
    identity. If the new id differs from the old, a :class:`TimelineIdentityError`
    is raised — the event's identity has changed.
    """
    if timestamp is None:
        raise TimelineValidationError("Cannot attach a None timestamp.")

    ts_result = validate_event_timestamp(timestamp)
    if not ts_result.valid:
        raise TimelineValidationError(
            "; ".join(i.message for i in ts_result.issues)
        )

    new_id = event_id(event.event_type, event.source_ref, timestamp)
    if new_id != event.event_id:
        raise TimelineIdentityError(
            f"Updated timestamp changes event identity: {event.event_id!r} -> {new_id!r}. "
            "Create a new event instead."
        )

    updated = TimelineEvent(
        event_id=new_id,
        source_ref=event.source_ref,
        event_type=event.event_type,
        timestamp=timestamp,
        phase=event.phase,
        chronos_phase=event.chronos_phase,
        interval=event.interval,
        temporal_confidence=event.temporal_confidence,
        status=event.status,
        specialist=event.specialist,
        detail=event.detail,
        metadata=deepcopy(event.metadata),
        provenance=deepcopy(event.provenance),
    )

    result = validate_timeline_event(updated)
    if not result.valid:
        raise TimelineValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return updated


def attach_interval(
    event: TimelineEvent,
    interval: EventInterval,
) -> TimelineEvent:
    """Return a new :class:`TimelineEvent` with an interval attached (immutable)."""
    iv_result = validate_event_interval(interval)
    if not iv_result.valid:
        raise InvalidIntervalError(
            "; ".join(i.message for i in iv_result.issues)
        )

    updated = TimelineEvent(
        event_id=event.event_id,
        source_ref=event.source_ref,
        event_type=event.event_type,
        timestamp=event.timestamp,
        phase=event.phase,
        chronos_phase=event.chronos_phase,
        interval=interval,
        temporal_confidence=event.temporal_confidence,
        status=event.status,
        specialist=event.specialist,
        detail=event.detail,
        metadata=deepcopy(event.metadata),
        provenance=deepcopy(event.provenance),
    )

    result = validate_timeline_event(updated)
    if not result.valid:
        raise TimelineValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return updated


def attach_temporal_confidence(
    event: TimelineEvent,
    confidence: TemporalConfidence,
) -> TimelineEvent:
    """Return a new :class:`TimelineEvent` with temporal confidence attached (immutable)."""
    updated = TimelineEvent(
        event_id=event.event_id,
        source_ref=event.source_ref,
        event_type=event.event_type,
        timestamp=event.timestamp,
        phase=event.phase,
        chronos_phase=event.chronos_phase,
        interval=event.interval,
        temporal_confidence=confidence,
        status=event.status,
        specialist=event.specialist,
        detail=event.detail,
        metadata=deepcopy(event.metadata),
        provenance=deepcopy(event.provenance),
    )

    result = validate_timeline_event(updated)
    if not result.valid:
        raise TimelineValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return updated


def attach_provenance(
    event: TimelineEvent,
    provenance: TimelineProvenance,
) -> TimelineEvent:
    """Return a new :class:`TimelineEvent` with provenance attached (immutable)."""
    result = validate_timeline_provenance(provenance)
    if not result.valid:
        raise TimelineValidationError(
            "; ".join(i.message for i in result.issues)
        )

    updated = TimelineEvent(
        event_id=event.event_id,
        source_ref=event.source_ref,
        event_type=event.event_type,
        timestamp=event.timestamp,
        phase=event.phase,
        chronos_phase=event.chronos_phase,
        interval=event.interval,
        temporal_confidence=event.temporal_confidence,
        status=event.status,
        specialist=event.specialist,
        detail=event.detail,
        metadata=deepcopy(event.metadata),
        provenance=deepcopy(provenance),
    )

    validation_result = validate_timeline_event(updated)
    if not validation_result.valid:
        raise TimelineValidationError(
            "; ".join(i.message for i in validation_result.issues)
        )
    return updated


def _datetime_epoch_millis(value: datetime) -> int:
    """Convert an aware datetime to epoch milliseconds using exact integer math."""
    epoch = datetime(1970, 1, 1, tzinfo=UTC)
    delta = value - epoch
    millis = (
        delta.days * 86_400_000
        + delta.seconds * 1_000
        + delta.microseconds // 1_000
    )
    if millis < 0:
        raise TimelineValidationError(
            f"Datetime timestamp must be non-negative, got {millis} milliseconds."
        )
    return millis


def normalize_timestamp(
    raw: Any,
    *,
    authority: TimestampAuthority = TimestampAuthority.L1,
    resolution: TemporalResolution = TemporalResolution.EXACT,
) -> EventTimestamp:
    """Normalize a raw timestamp value into an :class:`EventTimestamp`.

    Supports:
      - Firestore Timestamp (object with ``toMillis`` or ``seconds``/``nanoseconds``)
      - number (millis since epoch)
      - ISO string
      - ``datetime``
      - ``None`` → UNKNOWN resolution
      - partial date string (e.g., "2024-01", "2024", "January 2024")

    The normalized ``timestamp_key`` is what flows into identity, never the
    raw value.
    """
    if raw is None:
        return EventTimestamp(
            epoch_millis=None,
            resolution=TemporalResolution.UNKNOWN,
            authority=authority,
        )

    if isinstance(raw, datetime):
        dt = raw
        if dt.tzinfo is None:
            # Naive datetimes must be interpreted as UTC, not the host's local
            # timezone — otherwise identity depends on the platform's TZ setting.
            dt = dt.replace(tzinfo=UTC)
        return EventTimestamp(
            epoch_millis=_datetime_epoch_millis(dt),
            resolution=resolution,
            authority=authority,
        )

    if isinstance(raw, str):
        stripped = raw.strip()
        # Try ISO parse first.
        try:
            dt = datetime.fromisoformat(
                stripped[:-1] + "+00:00"
                if stripped[-1:] in ("Z", "z")
                else stripped
            )
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=UTC)
            return EventTimestamp(
                epoch_millis=int(dt.timestamp() * 1000),
                resolution=resolution,
                authority=authority,
            )
        except (ValueError, TypeError):
            pass
        # Try Date.parse-equivalent: parse as much as Python can.
        try:
            dt = datetime.strptime(stripped, "%Y-%m-%dT%H:%M:%S")
            dt = dt.replace(tzinfo=UTC)
            return EventTimestamp(
                epoch_millis=int(dt.timestamp() * 1000),
                resolution=resolution,
                authority=authority,
            )
        except (ValueError, TypeError):
            pass
        # Treat as partial date.
        if stripped:
            return EventTimestamp(
                epoch_millis=None,
                resolution=TemporalResolution.APPROXIMATE,
                partial_date=stripped,
                authority=authority,
            )

    if isinstance(raw, EventTimestamp):
        return raw

    # Firestore Timestamp-like objects: have toMillis() or seconds/nanoseconds
    if hasattr(raw, "toMillis"):
        try:
            millis = raw.toMillis()
        except (AttributeError, TypeError, ValueError, OverflowError):
            pass
        else:
            if isinstance(millis, bool) or not isinstance(millis, (int, float)):
                raise TimelineValidationError(
                    "Firestore toMillis() must return a number."
                )
            if isinstance(millis, float) and not math.isfinite(millis):
                raise TimelineValidationError(
                    "Firestore toMillis() must return a finite number."
                )
            if millis < 0:
                raise TimelineValidationError(
                    f"Firestore toMillis() must be non-negative, got {millis}."
                )
            return EventTimestamp(
                epoch_millis=int(millis),
                resolution=resolution,
                authority=authority,
            )

    if isinstance(raw, dict):
        if "seconds" in raw or "nanoseconds" in raw or "nanos" in raw:
            secs = raw.get("seconds", 0)
            nanos = raw.get("nanoseconds", raw.get("nanos", 0))
            if not isinstance(secs, int) or isinstance(secs, bool):
                raise TimelineValidationError(
                    "Firestore timestamp seconds must be an integer."
                )
            if not isinstance(nanos, int) or isinstance(nanos, bool):
                raise TimelineValidationError(
                    "Firestore timestamp nanoseconds must be an integer."
                )
            if not 0 <= nanos < 1_000_000_000:
                raise TimelineValidationError(
                    "Firestore timestamp nanoseconds must be in [0, 1000000000)."
                )
            epoch_millis = secs * 1000 + nanos // 1_000_000
            if epoch_millis < 0:
                raise TimelineValidationError(
                    "Firestore timestamp must be non-negative, "
                    f"got {epoch_millis} milliseconds."
                )
            return EventTimestamp(
                epoch_millis=epoch_millis,
                resolution=resolution,
                authority=authority,
            )

    if isinstance(raw, (int, float)):
        if isinstance(raw, bool):
            raise TimelineValidationError("Numeric timestamp must not be a boolean.")
        if isinstance(raw, float) and not math.isfinite(raw):
            raise TimelineValidationError("Numeric timestamp must be finite.")
        if raw < 0:
            raise TimelineValidationError(f"Numeric timestamp must be non-negative, got {raw}.")
        return EventTimestamp(
            epoch_millis=int(raw),
            resolution=resolution,
            authority=authority,
        )

    raise TimelineValidationError(
        f"Cannot normalize timestamp of type {type(raw).__name__}: {raw!r}"
    )


def order_events(
    events: list[TimelineEvent],
    *,
    direction: OrderDirection = OrderDirection.ASCENDING,
    detect_conflicts: bool = True,
) -> OrderingResult:
    """Order timeline events deterministically (immutable, returns new result).

    Delegates to :mod:`erie.tempus.ordering`. See the ordering module
    docstring for the full strategy.

    Never depends on insertion order, runtime state, storage id, or UUID.
    """
    from erie.tempus.ordering import order_events as _order

    return _order(events, direction=direction, detect_conflicts=detect_conflicts)


def canonicalize_timeline_event(
    event: TimelineEvent,
    *,
    is_duplicate_of: str | None = None,
    revision_group_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    provenance: TimelineProvenance | None = None,
    temporal_confidence: TemporalConfidence | None = None,
) -> CanonicalTimelineEvent:
    """Canonicalize a :class:`TimelineEvent` into a :class:`CanonicalTimelineEvent`."""
    if event is None:
        raise CanonicalizationError("Cannot canonicalize a None timeline event.")

    validation_result = validate_timeline_event(event)
    if not validation_result.valid:
        raise CanonicalizationError(
            "Cannot canonicalize an invalid event: "
            + "; ".join(i.message for i in validation_result.issues)
        )

    cid = canonical_event_id(event.event_type, event.source_ref, event.timestamp)

    if is_duplicate_of == cid:
        raise CanonicalizationError(
            "Canonical event must not be an exact duplicate of itself."
        )

    if is_duplicate_of is not None and not is_duplicate_of.startswith("canonical_event_"):
        raise CanonicalizationError("is_duplicate_of must be a 'canonical_event_' id.")

    merged_metadata = deepcopy(metadata if metadata is not None else event.metadata)

    canonical = CanonicalTimelineEvent(
        canonical_event_id=cid,
        event_id=event.event_id,
        source_ref=event.source_ref,
        event_type=event.event_type,
        timestamp=event.timestamp,
        phase=event.phase,
        chronos_phase=event.chronos_phase,
        interval=event.interval,
        temporal_confidence=temporal_confidence or event.temporal_confidence,
        status=event.status,
        specialist=event.specialist,
        detail=event.detail,
        exact_duplicate_of=is_duplicate_of,
        revision_group_id=revision_group_id,
        metadata=merged_metadata,
        provenance=deepcopy(provenance if provenance is not None else event.provenance),
    )

    result = validate_canonical_timeline_event(canonical)
    if not result.valid:
        raise CanonicalizationError("; ".join(i.message for i in result.issues))
    return canonical


def reverse_event(event: TimelineEvent) -> TimelineEvent:
    """Return the event unchanged — events are self-reversing.

    Unlike relationships (source→target), timeline events are
    self-describing: reversing an event in time is a new event with a
    different timestamp, not a swap of endpoints. This function is provided
    for symmetry with the relationships domain and is a no-op (returns
    a copy with identical identity).
    """
    if event is None:
        raise TimelineValidationError("Cannot reverse a None timeline event.")

    reversed_event = TimelineEvent(
        event_id=event.event_id,
        source_ref=event.source_ref,
        event_type=event.event_type,
        timestamp=event.timestamp,
        phase=event.phase,
        chronos_phase=event.chronos_phase,
        interval=event.interval,
        temporal_confidence=event.temporal_confidence,
        status=event.status,
        specialist=event.specialist,
        detail=event.detail,
        metadata=deepcopy(event.metadata),
        provenance=deepcopy(event.provenance),
    )

    return reversed_event


def resolve_event(
    event: TimelineEvent,
    *,
    confidence: TemporalConfidence | None = None,
    interval: EventInterval | None = None,
    provenance: TimelineProvenance | None = None,
    status: str | None = None,
    detail: str | None = None,
    specialist: str | None = None,
) -> TimelineEvent:
    """Return a new :class:`TimelineEvent` with resolved attributes (immutable).

    ``resolve_event`` is the canonical way to "promote" an event from a
    candidate (inferred/approximate timestamp) to a resolved (exact) event
    by attaching final confidence, interval, and provenance.
    """
    if status is not None and not status.strip():
        raise TimelineValidationError("status must not be empty when set.")

    resolved = TimelineEvent(
        event_id=event.event_id,
        source_ref=event.source_ref,
        event_type=event.event_type,
        timestamp=event.timestamp,
        phase=event.phase,
        chronos_phase=event.chronos_phase,
        interval=interval if interval is not None else event.interval,
        temporal_confidence=confidence if confidence is not None else event.temporal_confidence,
        status=status if status is not None else event.status,
        specialist=specialist if specialist is not None else event.specialist,
        detail=detail if detail is not None else event.detail,
        metadata=deepcopy(event.metadata),
        provenance=deepcopy(provenance if provenance is not None else event.provenance),
    )

    result = validate_timeline_event(resolved)
    if not result.valid:
        raise TimelineValidationError(
            "; ".join(i.message for i in result.issues)
        )
    return resolved
