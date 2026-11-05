"""ERIE Tempus Domain.

The canonical, storage-agnostic temporal layer for all ERIE workflows. Tempus
owns temporal semantics: timestamps, intervals, ordering, confidence, and
provenance. It does **not** build timelines, execute Chronos, or summarize.

Identity is deterministic (sha256-derived; no UUIDs, no creation timestamps,
no Firestore ids). See :mod:`erie.tempus.identity` for the canonical strategy.

Architecture:
  - ``erie.tempus`` (this package) — engine domain implementation:
    deterministic identity, immutable models, ordering, confidence,
    validation, canonicalization lifecycle, and abstract ports.

Semantics reference:
  - L1/L2/L3 timestamp authority (INGESTION_GLOSSARY.md:62-67)
  - Timestamp normalization (decisionLedgerModel.js:50-58;
    investigationObservatoryModel.js:3-8; investigationTimelineModel.js:10-21)
  - Deterministic ordering with SOURCE_ORDER tie-break
    (decisionLedgerModel.js:61,274-277)
  - Chronos lifecycle phases (INGESTION_GLOSSARY.md:20;
    INGESTION_SEQUENCE.md:43-57)
"""

from __future__ import annotations

from erie.tempus.confidence import (
    TEMPORAL_CONFIDENCE_CEILING,
    TEMPORAL_CONFIDENCE_FLOOR,
    TemporalConfidenceFactors,
    compute_temporal_confidence,
    confidence_factors,
)
from erie.tempus.contracts import (
    TimelineOrderingStrategy,
    TimelineRepository,
    TimelineValidator,
    get_event_by_id,
    insert_canonical_event,
    insert_event,
    is_canonical_event_id,
    is_event_id,
    resolve_canonical_event,
    upsert_canonical_event,
    upsert_event,
)
from erie.tempus.exceptions import (
    CanonicalizationError,
    InvalidIntervalError,
    TemporalOrderingError,
    TimelineConflictError,
    TimelineError,
    TimelineIdentityError,
    TimelineNotFoundError,
    TimelineValidationError,
)
from erie.tempus.identity import (
    CANONICAL_EVENT_PREFIX,
    EVENT_PREFIX,
    IDENTITY_HASH_LENGTH,
    SEPARATOR,
    canonical_event_id,
    event_from_identity,
    event_id,
    event_identity,
    is_event_known,
    normalize_source_ref,
    normalize_timestamp_key,
    source_order_weight,
    timestamp_key,
)
from erie.tempus.lifecycle import (
    attach_interval,
    attach_provenance,
    attach_temporal_confidence,
    attach_timestamp,
    canonicalize_timeline_event,
    create_event,
    create_event_identity,
    normalize_timestamp,
    order_events,
    resolve_event,
    reverse_event,
)
from erie.tempus.metrics import (
    TemporalBounds,
    TemporalGap,
    TemporalRelation,
    elapsed_between,
    interval_duration,
    overlaps,
    temporal_relation,
    timestamp_bounds,
)
from erie.tempus.models import (
    CanonicalTimelineEvent,
    ChainEntry,
    ChronosPhase,
    EventIdentity,
    EventInterval,
    EventTimestamp,
    IntervalGranularity,
    TemporalConfidence,
    TemporalEventType,
    TemporalPhase,
    TemporalResolution,
    TimelineAnchor,
    TimelineEvent,
    TimelineProvenance,
    TimelineSegment,
    TimestampAuthority,
)
from erie.tempus.ordering import (
    OrderDirection,
    OrderingResult,
    OrderKey,
    normalize_events,
    sort_key_for_event,
)
from erie.tempus.validation import (
    ValidationIssue,
    ValidationResult,
    validate_canonical_timeline_event,
    validate_event_interval,
    validate_event_timestamp,
    validate_temporal_confidence,
    validate_timeline_event,
    validate_timeline_provenance,
)

__all__ = [
    # Identity
    "IDENTITY_HASH_LENGTH",
    "CANONICAL_EVENT_PREFIX",
    "EVENT_PREFIX",
    "SEPARATOR",
    "canonical_event_id",
    "event_id",
    "event_identity",
    "event_from_identity",
    "is_event_known",
    "normalize_source_ref",
    "normalize_timestamp_key",
    "source_order_weight",
    "timestamp_key",
    # Models
    "CanonicalTimelineEvent",
    "ChainEntry",
    "ChronosPhase",
    "EventIdentity",
    "EventInterval",
    "EventTimestamp",
    "IntervalGranularity",
    "TemporalConfidence",
    "TemporalEventType",
    "TemporalPhase",
    "TemporalResolution",
    "TimelineAnchor",
    "TimelineEvent",
    "TimelineProvenance",
    "TimelineSegment",
    "TimestampAuthority",
    # Lifecycle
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
    # Ordering
    "OrderDirection",
    "OrderKey",
    "OrderingResult",
    "normalize_events",
    "sort_key_for_event",
    # Temporal mechanics
    "TemporalBounds",
    "TemporalGap",
    "TemporalRelation",
    "timestamp_bounds",
    "temporal_relation",
    "elapsed_between",
    "interval_duration",
    "overlaps",
    # Confidence
    "TemporalConfidenceFactors",
    "TEMPORAL_CONFIDENCE_CEILING",
    "TEMPORAL_CONFIDENCE_FLOOR",
    "compute_temporal_confidence",
    "confidence_factors",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_canonical_timeline_event",
    "validate_event_interval",
    "validate_event_timestamp",
    "validate_temporal_confidence",
    "validate_timeline_event",
    "validate_timeline_provenance",
    # Contracts
    "TimelineOrderingStrategy",
    "TimelineRepository",
    "TimelineValidator",
    "get_event_by_id",
    "insert_canonical_event",
    "insert_event",
    "is_canonical_event_id",
    "is_event_id",
    "resolve_canonical_event",
    "upsert_canonical_event",
    "upsert_event",
    # Exceptions
    "CanonicalizationError",
    "InvalidIntervalError",
    "TemporalOrderingError",
    "TimelineConflictError",
    "TimelineError",
    "TimelineIdentityError",
    "TimelineNotFoundError",
    "TimelineValidationError",
]
