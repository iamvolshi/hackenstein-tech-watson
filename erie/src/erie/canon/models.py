"""Canon-domain models.

Frozen, immutable dataclasses for the canonical historical record of an
investigation. Canon defines what happened, when it happened, how certain we
are, what evidence supports it, and how events relate to one another.

Canon is **not** Chronos — Chronos may eventually build or update Canon, but
Canon is the engine's authoritative record.

Identity strategy (deterministic, ERIE-authoritative; no UUIDs, no creation
timestamps, no storage ids):
  - event_id       = "event_"     + sha256(kind|description|temporal_ref)[:16]
  - canonical_id   = "canon_"      + sha256(kind|description|temporal_ref)[:16]

The ``temporal_ref`` is the normalized temporal fingerprint — never a creation
timestamp or storage id.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class CanonicalEventType(StrEnum):
    """Built-in canon event types covering the historical record vocabulary.

    Additional types can be registered at runtime via
    :func:`register_canon_event_type` (OCME-012 §extensibility) so that engine
    internals never need to change to introduce new vocabulary.
    """

    OBSERVATION = "observation"
    INTERACTION = "interaction"
    DECISION = "decision"
    TRANSITION = "transition"
    ACQUISITION = "acquisition"
    RECONSTRUCTION = "reconstruction"
    SYSTEM = "system"
    UNKNOWN = "unknown"

    @property
    def is_builtin(self) -> bool:
        """True if this type is a built-in (engine-authored) canon event type."""
        return True


_EXTENSION_REGISTRY: set[str] = set()


def register_canon_event_type(name: str) -> str:
    """Register a new canon event type without modifying engine internals.

    Returns the normalized (lowercase, stripped, whitespace-collapsed) type
    string so callers can use it directly as a ``CanonicalEventType``-compatible
    value.

    Example::

        ext_type = register_canon_event_type("financial_transaction")
        event = create_canon_event("Transfer completed", ext_type, ...)
    """
    normalized = " ".join(str(name).lower().strip().split())
    if not normalized:
        raise ValueError("Canon event type name must be non-empty.")
    _EXTENSION_REGISTRY.add(normalized)
    return normalized


def is_valid_canon_event_type(value: str | CanonicalEventType) -> bool:
    """True if ``value`` is a known built-in or registered canon event type."""
    s = str(value)
    try:
        CanonicalEventType(s)
        return True
    except ValueError:
        pass
    return s in _EXTENSION_REGISTRY


def _format_type_value(event_type: str | CanonicalEventType) -> str:
    """Normalize a canon-event-type value for identity derivation."""
    return str(event_type)


class TimePrecision(StrEnum):
    """Precision of a temporal reference.

    Preserves the notion of certainty in timing (INGESTION_GLOSSARY.md:62-67
    timestamp authority levels; INGESTION_INVARIANTS.md warning categories for
    missing/ambiguous temporal data).
    """

    EXACT = "exact"
    DATE_ONLY = "date_only"
    RANGE = "range"
    UNKNOWN = "unknown"
    INFERRED = "inferred"
    ESTIMATED = "estimated"


class TemporalConfidenceLevel(StrEnum):
    """Confidence in the temporal placement of a canon event."""

    CERTAIN = "certain"
    PROBABLE = "probable"
    POSSIBLE = "possible"
    GUESSED = "guessed"


class EvidenceKind(StrEnum):
    """Kind of evidence reference backing a canon event."""

    EVIDENCE = "evidence"
    CLAIM = "claim"
    ENTITY = "entity"
    RELATIONSHIP = "relationship"
    OBSERVATION = "observation"


class EventStatus(StrEnum):
    """Lifecycle status of a canon event."""

    ACTIVE = "active"
    RETIRED = "retired"
    MERGED = "merged"
    SUPERSEDED = "superseded"


@dataclass(frozen=True)
class TemporalReference:
    """An immutable temporal reference for a canon event.

    Supports:
      - exact timestamps (epoch_millis)
      - date-only values (date_only)
      - time ranges (range_start, range_end)
      - unknown time (precision=UNKNOWN)
      - inferred time (precision=INFERRED)
      - estimated time (precision=ESTIMATED)

    Uncertainty is represented explicitly via ``precision`` and ``confidence``.
    Identity depends only on the normalized temporal fingerprint, never on
    caller-supplied timestamps that happen to ride along as provenance data.

    Structural invariants (valid combinations of precision + values) are
    enforced by :mod:`erie.canon.validation`, not at construction time,
    mirroring the Tempus domain's EventTimestamp pattern.
    """

    precision: TimePrecision = TimePrecision.UNKNOWN
    epoch_millis: int | None = None
    date_only: str | None = None
    range_start: int | None = None
    range_end: int | None = None
    timezone: str | None = None
    description: str = ""

    @property
    def is_known(self) -> bool:
        """True if the temporal reference carries a concrete time."""
        if self.precision == TimePrecision.UNKNOWN:
            return False
        if self.precision == TimePrecision.EXACT:
            return self.epoch_millis is not None
        if self.precision == TimePrecision.DATE_ONLY:
            return bool(self.date_only)
        if self.precision == TimePrecision.RANGE:
            return self.range_start is not None or self.range_end is not None
        return True

    @property
    def primary_epoch_millis(self) -> int | None:
        """The primary epoch millis for this reference (start of range, or exact)."""
        if self.precision == TimePrecision.RANGE:
            return self.range_start
        return self.epoch_millis

    def temporal_fingerprint(self) -> str:
        """Deterministic normalized fingerprint used for identity derivation.

        Mirrors the tempus identity strategy: normalized representation only,
        never the raw input.
        """
        if self.precision == TimePrecision.UNKNOWN:
            return "unknown"
        if self.precision == TimePrecision.RANGE:
            start = str(self.range_start) if self.range_start is not None else "none"
            end = str(self.range_end) if self.range_end is not None else "none"
            return f"range:{start}|{end}"
        if self.precision == TimePrecision.DATE_ONLY:
            return f"date:{self.date_only or ''}"
        if self.epoch_millis is not None:
            return str(self.epoch_millis)
        if self.date_only:
            return f"date:{self.date_only}"
        return "unknown"


@dataclass(frozen=True)
class TimeSpan:
    """An immutable time span bounded by start and end :class:`TemporalReference`.

    ``duration_ms`` is the computed duration in milliseconds when both
    endpoints are exact epoch timestamps. May be None for partial dates or
    ranges with a single endpoint.
    """

    start: TemporalReference
    end: TemporalReference
    duration_ms: int | None = None

    @property
    def is_valid(self) -> bool:
        """True if the span ordering is consistent."""
        s = self.start.primary_epoch_millis
        e = self.end.primary_epoch_millis
        if s is None or e is None:
            return True
        return s <= e


@dataclass(frozen=True)
class CanonEventConfidence:
    """Immutable confidence describing certainty that an event occurred and its
    temporal placement is correct.

    Three independent confidence dimensions:
      - ``occurrence``: certainty that the event occurred.
      - ``temporal``: certainty that the timestamp is correct.
      - ``ordering``: certainty that the ordering is correct.

    Each is in [0, 1]. Preserves SHERLOCK's composite confidence structure
    (claimEngine.js:264-312) adapted to the three-way split.
    """

    occurrence: float = 1.0
    temporal: float = 1.0
    ordering: float = 1.0
    method: str = "explicit"
    evidence_ids: tuple[str, ...] = ()
    claim_ids: tuple[str, ...] = ()
    sources: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name, val in (
            ("occurrence", self.occurrence),
            ("temporal", self.temporal),
            ("ordering", self.ordering),
        ):
            if val < 0.0 or val > 1.0:
                raise ValueError(
                    f"CanonEventConfidence.{name} must be in [0, 1], got {val}."
                )

    @property
    def overall(self) -> float:
        """Composite confidence (geometric mean, rounded to 2 dp)."""
        vals = [self.occurrence, self.temporal, self.ordering]
        product = 1.0
        for v in vals:
            product *= v
        return float(round(product ** (1.0 / len(vals)), 2))


@dataclass(frozen=True)
class EventReference:
    """A reference to an originating evidence/claim/entity/relationship that
    supports a canon event.

    Preserves SHERLOCK's provenance traceability (provenanceModel.js normalize*
    patterns; decisionLedgerModel.js:82-120).
    """

    reference_id: str
    kind: EvidenceKind = EvidenceKind.EVIDENCE
    description: str = ""
    supporting: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ChainEntry:
    """A single, immutable chain-of-custody event for a canon record."""

    stage: str
    actor: str
    description: str = ""
    occurred_at: datetime | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CanonProvenance:
    """Immutable provenance bound to a canon event.

    The engine never generates timestamps; ``occurred_at`` on chain entries is
    caller-supplied provenance *data* only. Identity never depends on
    provenance timestamps.

    Fields:
      - origin: where the event was identified (source descriptor).
      - acquisition_method: how the event entered ERIE (free-form).
      - chain_of_custody: ordered audit trail of custody events.
      - evidence_references: originating evidence backing the event.
      - claim_references: originating claims backing the event.
      - entity_references: originating entities backing the event.
      - relationship_references: originating relationships backing the event.
      - merge_lineage: event_ids of events merged into this canon event.
      - confidence: [0, 1] confidence in the event's occurrence.
      - metadata: arbitrary caller-supplied provenance data.
    """

    origin: str
    acquisition_method: str
    chain_of_custody: tuple[ChainEntry, ...] = ()
    evidence_references: tuple[str, ...] = ()
    claim_references: tuple[str, ...] = ()
    entity_references: tuple[str, ...] = ()
    relationship_references: tuple[str, ...] = ()
    merge_lineage: tuple[str, ...] = ()
    confidence: float = 1.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.confidence < 0.0 or self.confidence > 1.0:
            raise ValueError("CanonProvenance.confidence must be in [0, 1].")


@dataclass(frozen=True)
class CanonEvent:
    """A candidate canon event in the authoritative historical record.

    ``event_id`` is deterministic (kind + description + temporal_ref).
    Identity never changes after creation. ``temporal_ref``,
    ``confidence``, and ``provenance`` are attached separately via the
    lifecycle (never mutate in place).
    """

    event_id: str
    event_type: str
    description: str
    temporal_ref: TemporalReference | None = None
    time_span: TimeSpan | None = None
    confidence: CanonEventConfidence | None = None
    status: EventStatus = EventStatus.ACTIVE
    evidence_refs: tuple[EventReference, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)
    provenance: CanonProvenance | None = None

    def __str__(self) -> str:
        return self.event_id


@dataclass(frozen=True)
class Canon:
    """The authoritative historical record of an investigation.

    A Canon is the immutable, ordered collection of canonical canon events that
    define what happened, when it happened, how certain we are, what evidence
    supports it, and how events relate to one another.

    ``canon_id`` is deterministic from the set of event ids (sorted), the
    investigation id, and the schema version — enabling reproducible canon
    identity across re-processing.
    """

    canon_id: str
    investigation_id: str
    events: tuple["CanonEvent", ...] = ()
    canonical_events: tuple["CanonicalCanonEvent", ...] = ()
    version: int = 1
    sorted_keys: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def __str__(self) -> str:
        return self.canon_id


@dataclass(frozen=True)
class CanonicalCanonEvent:
    """A canonical, deduplicated canon event in the engine's historical record.

    ``canonical_id`` is derived from the deterministic identity so that the
    same event canonicalizes to one id regardless of source. Mirrors SHERLOCK's
    canonicalization (artifactInventoryModel.js exactDuplicateOf/revisionGroupId).
    """

    canonical_id: str
    event_id: str
    event_type: str
    description: str
    temporal_ref: TemporalReference | None = None
    time_span: TimeSpan | None = None
    confidence: CanonEventConfidence | None = None
    status: EventStatus = EventStatus.ACTIVE
    evidence_refs: tuple[EventReference, ...] = ()
    exact_duplicate_of: str | None = None
    revision_group_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    provenance: CanonProvenance | None = None

    def __str__(self) -> str:
        return self.canonical_id


__all__ = [
    "Canon",
    "CanonEvent",
    "CanonEventConfidence",
    "CanonProvenance",
    "CanonicalCanonEvent",
    "ChainEntry",
    "EvidenceKind",
    "EventReference",
    "EventStatus",
    "TimePrecision",
    "TimeSpan",
    "TemporalConfidenceLevel",
    "TemporalReference",
    "is_valid_canon_event_type",
    "register_canon_event_type",
]
