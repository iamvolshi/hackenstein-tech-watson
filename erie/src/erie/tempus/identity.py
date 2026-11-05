"""Deterministic temporal-event identity.

ERIE-authoritative temporal identity strategy — every id is a pure function of
the event's content fingerprint (kind + phase + source_type + normalized
timestamp + source_id). No UUIDs, no timestamps of creation, no runtime state,
no Firestore ids participate in any identity.

  timestamp_key = epoch_millis (exact) | partial_date string | "range:start:end"
  event_id       = "event_"          + sha256(kind|phase|type|timestamp_key|source)[:16]
  canonical_id   = "canonical_event_" + sha256(kind|phase|type|timestamp_key|source)[:16]

The timestamp used for identity is the *normalized timestamp representation*,
not a creation timestamp or storage id. Identity is therefore stable across
re-ingestion, re-processing, and cross-investigation reuse.

References:
  - decisionLedgerModel.js:41-43,71-86: deterministic claimId from SHA256[:16].
  - decisionLedgerModel.js:64-66: dedup key = agent:label:sourceCollection.
  - investigationObservatoryModel.js:19: event phases/kinds, deterministic sort.
  - investigationTimelineModel.js:10-21,84-91: timestamp normalization + ordering.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from erie.shared.hashing import (
    _sha256_hex,
    _truncate,
)
from erie.tempus.exceptions import TimelineValidationError
from erie.tempus.models import (
    ChronosPhase,
    EventIdentity,
    EventInterval,
    EventTimestamp,
    TemporalConfidence,
    TemporalEventType,
    TemporalPhase,
    TemporalResolution,
    TimelineEvent,
    TimelineProvenance,
)

__all__ = [
    "IDENTITY_HASH_LENGTH",
    "CANONICAL_EVENT_PREFIX",
    "EVENT_PREFIX",
    "SEPARATOR",
    "TIMELINE_EVENT_SORT_KEY",
    "canonical_event_id",
    "event_id",
    "event_identity",
    "event_from_identity",
    "normalize_source_ref",
    "normalize_timestamp_key",
    "is_event_known",
    "source_order_weight",
    "timestamp_key",
]

IDENTITY_HASH_LENGTH = 16
CANONICAL_EVENT_PREFIX = "canonical_event_"
EVENT_PREFIX = "event_"
SEPARATOR = "|"

_SOURCE_ORDER_WEIGHTS: dict[str, int] = {
    "decision": 0,
    "claim": 1,
    "synthesis": 2,
    "task": 3,
    "finding": 4,
    "evidence": 5,
    "recommendation": 6,
    "question": 7,
    "assignment": 8,
    "telemetry": 9,
}


def source_order_weight(event_type: TemporalEventType) -> int:
    """Return the deterministic source-order weight for an event type.

    Mirrors SHERLOCK's SOURCE_ORDER deterministic tie-break
    (decisionLedgerModel.js:60-61) adapted to temporal event kinds.
    Lower weight sorts first (earlier in deterministic tie-break).
    """
    key = event_type.value
    if key in _SOURCE_ORDER_WEIGHTS:
        return _SOURCE_ORDER_WEIGHTS[key]
    return 99


def normalize_source_ref(ref: str) -> str:
    """Normalize a source reference string for identity derivation."""
    if not ref:
        return ""
    return " ".join(str(ref).lower().strip().split())


def normalize_timestamp_key(ts: EventTimestamp) -> str:
    """Produce the deterministic timestamp key used for identity.

    For EXACT timestamps: the epoch millis as a string.
    For APPROXIMATE/INFERRED: the epoch millis (best known) or partial date.
    For UNKNOWN: the string "unknown".
    For RANGE: "range:{start}|{end}".

    This is never the raw input value — only the normalized representation.
    """
    if ts.resolution == TemporalResolution.UNKNOWN:
        return "unknown"
    if ts.resolution == TemporalResolution.RANGE:
        start = ts.start_epoch_millis if ts.start_epoch_millis is not None else "none"
        end = ts.end_epoch_millis if ts.end_epoch_millis is not None else "none"
        return f"range:{start}|{end}"
    if ts.partial_date is not None and ts.partial_date:
        return f"partial:{normalize_source_ref(ts.partial_date)}"
    if ts.epoch_millis is not None:
        return str(ts.epoch_millis)
    return "unknown"


def timestamp_key(ts: EventTimestamp) -> str:
    """Alias for :func:`normalize_timestamp_key`."""
    return normalize_timestamp_key(ts)


def is_event_known(ts: EventTimestamp) -> bool:
    """True if the event has a known timestamp (not UNKNOWN resolution)."""
    return ts is not None and ts.is_known


def _identity_payload(
    event_type: TemporalEventType,
    source_ref: str,
    ts_key: str,
) -> str:
    normalized_source = normalize_source_ref(source_ref)
    # Escape the escape character first so this remains injective. This keeps
    # legacy ids unchanged for the common case while making source and
    # timestamp components unambiguous when either contains a separator.
    normalized_source = normalized_source.replace("%", "%25").replace(
        SEPARATOR, "%7c"
    )
    return (
        f"{event_type.value}{SEPARATOR}"
        f"{normalized_source}{SEPARATOR}"
        f"{ts_key}"
    )


def event_id(
    event_type: TemporalEventType,
    source_ref: str,
    ts: EventTimestamp,
) -> str:
    """Deterministic event id from event type + source + normalized timestamp."""
    ts_key = normalize_timestamp_key(ts)
    payload = _identity_payload(event_type, source_ref, ts_key)
    return f"{EVENT_PREFIX}{_truncate(_sha256_hex(payload))}"


def canonical_event_id(
    event_type: TemporalEventType,
    source_ref: str,
    ts: EventTimestamp,
) -> str:
    """Deterministic canonical event id from event type + source + timestamp.

    Canonicalization dedups by identity: identical events canonicalize
    to one id regardless of source, preserving SHERLOCK's content-based
    identity and deduplication semantics.
    """
    ts_key = normalize_timestamp_key(ts)
    payload = _identity_payload(event_type, source_ref, ts_key)
    return f"{CANONICAL_EVENT_PREFIX}{_truncate(_sha256_hex(payload))}"


def event_identity(
    event_type: TemporalEventType,
    source_ref: str,
    ts: EventTimestamp,
    *,
    evidence_count: int = 0,
) -> EventIdentity:
    """Compute the full deterministic identity bundle for a temporal event.

    Returns :class:`EventIdentity` bundling ``event_id``,
    ``canonical_event_id``, ``event_type``, ``resolution``,
    ``timestamp_key``, ``source_ref``, and ``evidence_count``.
    """
    ts_key = normalize_timestamp_key(ts)
    eid = event_id(event_type, source_ref, ts)
    cid = canonical_event_id(event_type, source_ref, ts)
    return EventIdentity(
        event_id=eid,
        canonical_event_id=cid,
        event_type=event_type,
        resolution=ts.resolution,
        timestamp_key=ts_key,
        source_ref=normalize_source_ref(source_ref),
        evidence_count=evidence_count,
    )


def event_from_identity(
    identity: EventIdentity,
    timestamp: EventTimestamp,
    *,
    phase: TemporalPhase = TemporalPhase.SPECIALIST_EXECUTION,
    status: str = "recorded",
    chronos_phase: ChronosPhase = ChronosPhase.NOT_REQUESTED,
    specialist: str | None = None,
    detail: str = "",
    metadata: dict[str, Any] | None = None,
    provenance: TimelineProvenance | None = None,
    interval: EventInterval | None = None,
    temporal_confidence: TemporalConfidence | None = None,
) -> TimelineEvent:
    """Construct a :class:`TimelineEvent` from a pre-computed :class:`EventIdentity`."""
    expected = event_identity(
        identity.event_type,
        identity.source_ref,
        timestamp,
        evidence_count=identity.evidence_count,
    )
    if identity != expected:
        raise TimelineValidationError(
            "Event identity does not match the supplied timestamp and source."
        )
    event = TimelineEvent(
        event_id=identity.event_id,
        source_ref=identity.source_ref,
        event_type=identity.event_type,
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
    from erie.tempus.validation import validate_timeline_event

    result = validate_timeline_event(event)
    if not result.valid:
        raise TimelineValidationError("; ".join(issue.message for issue in result.issues))
    return event


TIMELINE_EVENT_SORT_KEY = "timeline_event_sort_key"
