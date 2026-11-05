"""ERIE Canon Domain.

Canon is the authoritative historical record of an investigation. It defines
what happened, when it happened, how certain we are, what evidence supports it,
and how events relate to one another.

Canon is **not** Chronos — Chronos may eventually build or update Canon, but
Canon is the engine's source of truth for historical knowledge.

Identity is deterministic (sha256-derived; no UUIDs, no creation timestamps,
no Firestore ids). See :mod:`erie.canon.identity` for the canonical strategy.

Architecture:
  - ``erie.canon`` (this package) — engine domain implementation:
    deterministic identity, immutable models, ordering, confidence,
    validation, canonicalization lifecycle, and abstract ports.

Semantics reference:
  - decisionLedgerModel.js:41-43,274-277: deterministic identity + ordering
  - investigationTimelineModel.js:10-21: timestamp normalization + ordering
  - entity identity.py: sha256-based deterministic identity pattern
  - chronosLifecycle.js: lifecycle status model (status, transitions)
"""

from __future__ import annotations

from erie.canon.contracts import (
    CanonIdentityProvider,
    CanonRepository,
    CanonValidator,
    get_canonical_event_by_id,
    get_event_by_id,
    insert_canonical_event,
    insert_event,
    is_event_id,
    upsert_canonical_event,
    upsert_event,
    validate_canon,
)
from erie.canon.exceptions import (
    CanonCanonicalizationError,
    CanonConflictError,
    CanonError,
    CanonIdentityError,
    CanonMergeError,
    CanonNotFoundError,
    CanonOrderingError,
    CanonSplitError,
    CanonTemporalError,
    CanonValidationError,
)
from erie.canon.identity import (
    CANON_EVENT_PREFIX,
    EVENT_ID_PREFIX,
    IDENTITY_HASH_LENGTH,
    SEPARATOR,
    CanonIdentity,
    canonical_event_id,
    event_id,
    event_identity,
    is_canon_event_id,
    is_canonical_event_id,
    is_valid_canon_event_type,
    normalize_description,
    normalize_temporal_ref,
    register_canon_event_type,
)
from erie.canon.lifecycle import (
    attach_provenance,
    canonicalize_canon_event,
    create_event,
    create_identity,
    merge_events,
    order_events,
    sort_canon,
    split_event,
    update_confidence,
    validate,
)
from erie.canon.models import (
    Canon,
    CanonEvent,
    CanonEventConfidence,
    CanonicalCanonEvent,
    CanonicalEventType,
    CanonProvenance,
    ChainEntry,
    EventReference,
    EventStatus,
    EvidenceKind,
    TemporalConfidenceLevel,
    TemporalReference,
    TimePrecision,
    TimeSpan,
)
from erie.canon.ordering import (
    OrderDirection,
    OrderingResult,
    OrderKey,
    OrderRelation,
    compare_events,
    sort_key_for_event,
    source_order_weight,
)
from erie.canon.validation import (
    ValidationIssue,
    ValidationResult,
    validate_canon_event,
    validate_canon_event_confidence,
    validate_canon_provenance,
    validate_canonical_canon_event,
    validate_event_reference,
    validate_temporal_reference,
    validate_time_span,
)

__all__ = [
    # Identity
    "IDENTITY_HASH_LENGTH",
    "CANON_EVENT_PREFIX",
    "EVENT_ID_PREFIX",
    "SEPARATOR",
    "CanonIdentity",
    "canonical_event_id",
    "event_id",
    "event_identity",
    "is_canon_event_id",
    "is_canonical_event_id",
    "is_event_id",
    "is_valid_canon_event_type",
    "is_valid_canon_event_type",
    "normalize_description",
    "normalize_temporal_ref",
    "register_canon_event_type",
    # Models
    "Canon",
    "CanonEvent",
    "CanonEventConfidence",
    "CanonProvenance",
    "CanonicalCanonEvent",
    "CanonicalEventType",
    "ChainEntry",
    "EvidenceKind",
    "EventReference",
    "EventStatus",
    "TimePrecision",
    "TimeSpan",
    "TemporalConfidenceLevel",
    "TemporalReference",
    # Ordering
    "OrderDirection",
    "OrderKey",
    "OrderRelation",
    "OrderingResult",
    "compare_events",
    "sort_key_for_event",
    "source_order_weight",
    # Lifecycle
    "attach_provenance",
    "canonicalize_canon_event",
    "create_event",
    "create_identity",
    "merge_events",
    "order_events",
    "sort_canon",
    "split_event",
    "update_confidence",
    "validate",
    # Validation
    "ValidationIssue",
    "ValidationResult",
    "validate_canon_event",
    "validate_canonical_canon_event",
    "validate_canon_event_confidence",
    "validate_canon_provenance",
    "validate_event_reference",
    "validate_temporal_reference",
    "validate_time_span",
    # Contracts
    "CanonIdentityProvider",
    "CanonRepository",
    "CanonValidator",
    "get_canonical_event_by_id",
    "get_event_by_id",
    "insert_canonical_event",
    "insert_event",
    "upsert_canonical_event",
    "upsert_event",
    "validate_canon",
    # Exceptions
    "CanonCanonicalizationError",
    "CanonConflictError",
    "CanonError",
    "CanonIdentityError",
    "CanonMergeError",
    "CanonNotFoundError",
    "CanonOrderingError",
    "CanonSplitError",
    "CanonTemporalError",
    "CanonValidationError",
]
