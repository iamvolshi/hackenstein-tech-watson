"""Tempus-domain models.

Frozen, immutable dataclasses for the canonical temporal domain. These are the
shapes the Tempus engine moves; they carry no vendor types and no persistence
concerns.

Identity strategy (deterministic, ERIE-authoritative; no UUIDs, no runtime,
no insertion order, no Firestore ids):
  - event_id         = "event_"          + sha256(kind|phase|source_type|timestamp_key|source_id)[:16]
  - canonical_event  = "canonical_event_" + sha256(kind|phase|source_type|timestamp_key|source_id)[:16]

The ``timestamp_key`` is the normalized temporal representation (epoch millis
for exact timestamps, or a partial-date string for partial dates) — never the
original raw value.

Temporal semantics preserve:
  - SHERLOCK L1/L2/L3 timestamp authority (INGESTION_GLOSSARY.md:62-67)
  - Deterministic timestamp normalization (decisionLedgerModel.js:50-58;
    investigationObservatoryModel.js:3-8; investigationTimelineModel.js:10-21)
  - Deterministic ordering with tie-breaks (decisionLedgerModel.js:274-277;
    investigationObservatoryModel.js:125)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from math import isfinite
from typing import Any


class TemporalResolution(StrEnum):
    """Granularity / reliability of a timestamp.

    Mirrors SHERLOCK's timestamp authority levels (INGESTION_GLOSSARY.md:62-67)
    and the distinction between exact, inferred, approximate, and unknown
    dates preserved in the ingestion pipeline (INGESTION_GLOSSARY.md:23:
    complete_with_warnings may have "missing timestamps").
    """

    EXACT = "exact"
    APPROXIMATE = "approximate"
    INFERRED = "inferred"
    UNKNOWN = "unknown"
    RANGE = "range"


class TimestampAuthority(StrEnum):
    """Source level of timestamp authority (INGESTION_GLOSSARY.md:62-67).

    L1 — original / embedded / source-native evidence.
    L2 — source-level inferred authority.
    L3 — ingestion-based authority.
    """

    L1 = "l1"
    L2 = "l2"
    L3 = "l3"


class ChronosPhase(StrEnum):
    """Chronos reconstruction phases (INGESTION_SEQUENCE.md:43-57).

    The lifecycle state of a timeline reconstruction. These are the
    engine-level phases the Wiggins Evidence Association Specialist operates
    through (INGESTION_ARCHITECTURE.md:40-42).
    """

    NOT_REQUESTED = "not_requested"
    QUEUED = "queued"
    BUILDING = "building"
    COMPLETE = "complete"
    COMPLETE_WITH_WARNINGS = "complete_with_warnings"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    CANCELLED = "cancelled"


class TemporalEventType(StrEnum):
    """Kinds of temporal events in the investigatory timeline.

    Derived from investigationObservatoryModel.js:15-21 (event phases and
    kinds) and decisionLedgerModel.js:40-53 (event classification).
    """

    INVESTIGATION = "investigation"
    PHASE = "phase"
    DEPTH = "depth"
    REVISION = "revision"
    TELEMETRY = "telemetry"
    ASSIGNMENT = "assignment"
    TASK = "task"
    LLM = "llm"
    FINDING = "finding"
    CHALLENGE = "challenge"
    HYPOTHESIS = "hypothesis"
    ASSUMPTION = "assumption"
    RECOMMENDATION = "recommendation"
    CLAIM = "claim"
    QUESTION = "question"
    CYCLE = "cycle"
    DECISION = "decision"
    REPORT = "report"
    SESSION = "session"
    SPECIALIST_PERFORMANCE = "specialist_perf"
    TRUST = "trust"
    LEARNING_RECOMMENDATION = "learning_rec"
    EVIDENCE = "evidence"
    ARTIFACT = "artifact"


class TemporalPhase(StrEnum):
    """Observable phases in the investigatory lifecycle.

    Derived from investigationObservatoryModel.js:19 and
    INGESTION_ARCHITECTURE.md:26-27.
    """

    LIFECYCLE = "lifecycle"
    SPECIALIST_EXECUTION = "specialist_execution"
    SYNTHESIS = "synthesis"
    PROGRESSIVE = "progressive"
    COORDINATION = "coordination"
    SYSTEM = "system"


class IntervalGranularity(StrEnum):
    """Granularity of a partial-date interval representation.

    For intervals where exact start/end are unknown but a coarser period
    is known (e.g., "January 2024", "Q2 2023", "2021").
    """

    YEAR = "year"
    QUARTER = "quarter"
    MONTH = "month"
    WEEK = "week"
    DAY = "day"
    HOUR = "hour"
    MINUTE = "minute"
    SECOND = "second"


@dataclass(frozen=True)
class TimelineProvenance:
    """Provenance bound to a temporal event.

    The engine never generates timestamps; any ``occurred_at``-like data is
    caller-supplied provenance *data* only. Identity never depends on
    provenance timestamps.

    Mirrors SHERLOCK's provenance tracking (provenanceModel.js normalize*
    patterns) and decisionLedgerModel's `origin`/`agent` schema
    (decisionLedgerModel.js:82-120).
    """

    origin: str
    creator: str
    derivation_chain: tuple[str, ...] = ()
    confidence: float = 1.0
    confidence_method: str = "explicit"
    authority: TimestampAuthority = TimestampAuthority.L1
    metadata: dict[str, Any] = field(default_factory=dict)
    chain_of_custody: tuple["ChainEntry", ...] = ()


@dataclass(frozen=True)
class ChainEntry:
    """A single, immutable chain-of-custody event for a temporal record."""

    stage: str
    actor: str
    description: str = ""
    occurred_at: datetime | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class EventTimestamp:
    """A single timestamp with resolution and confidence metadata.

    Represents exact, approximate, inferred, unknown, or range timestamps.
    For ``RANGE`` resolution, exactly one of ``start_epoch`` / ``end_epoch``
    (or both) may be set, and ``is_range`` should be True on the
    :class:`EventTimestamp` instance.

    The engine never derives identity from ``occurred_at`` or any provenance
    timestamp — only from the normalized ``timestamp_key`` (epoch millis for
    exact, or the partial-date string).
    """

    epoch_millis: int | None = None
    resolution: TemporalResolution = TemporalResolution.EXACT
    confidence: float = 1.0
    authority: TimestampAuthority = TimestampAuthority.L1
    timezone: str | None = None
    partial_date: str | None = None
    start_epoch_millis: int | None = None
    end_epoch_millis: int | None = None

    @property
    def is_known(self) -> bool:
        """True if a concrete timestamp representation is available."""
        if self.resolution == TemporalResolution.UNKNOWN:
            return False
        if self.resolution == TemporalResolution.RANGE:
            return self.start_epoch_millis is not None or self.end_epoch_millis is not None
        return self.epoch_millis is not None or bool(self.partial_date)

    @property
    def is_range(self) -> bool:
        """True if this timestamp represents a range (start and/or end)."""
        return self.resolution == TemporalResolution.RANGE

    @property
    def primary_epoch_millis(self) -> int | None:
        """The primary epoch millis for this timestamp (start of range, or exact)."""
        if self.resolution == TemporalResolution.RANGE:
            return self.start_epoch_millis
        return self.epoch_millis


@dataclass(frozen=True)
class EventInterval:
    """An interval bounded by :class:`EventTimestamp` start and end.

    ``duration_ms`` is the computed duration in milliseconds when both
    endpoints are exact epoch timestamps. May be None for partial dates
    or ranges with a single endpoint.
    """

    start: EventTimestamp
    end: EventTimestamp
    duration_ms: int | None = None
    granularity: IntervalGranularity | None = None

    @property
    def is_valid(self) -> bool:
        """True if the interval ordering is consistent.

        Open intervals (either bound unknown) are valid; a closed interval is
        valid only when start is not after end. This holds uniformly for exact
        and RANGE timestamps.
        """
        start = self.start.primary_epoch_millis
        end = self.end.primary_epoch_millis
        if start is None or end is None:
            return True
        return start <= end


@dataclass(frozen=True)
class TemporalConfidence:
    """Confidence in a temporal assignment, independent of chronology.

    Preserves SHERLOCK's confidence model (claimModel.js:55-62;
    claimEngine.js:264-312) but scoped to temporal certainty: how sure we
    are that a timestamp or interval is correct, separate from the
    chronological ordering.
    """

    level: float = 1.0
    basis: str = "explicit"
    method: str = "explicit"
    authority: TimestampAuthority = TimestampAuthority.L1
    evidence_count: int = 0

    def __post_init__(self) -> None:
        if (
            isinstance(self.level, bool)
            or not isinstance(self.level, (int, float))
            or not isfinite(self.level)
            or not 0.0 <= self.level <= 1.0
        ):
            raise ValueError(
                f"TemporalConfidence.level must be a finite number in [0, 1], "
                f"got {self.level!r}."
            )
        if (
            not isinstance(self.evidence_count, int)
            or isinstance(self.evidence_count, bool)
            or self.evidence_count < 0
        ):
            raise ValueError(
                "TemporalConfidence.evidence_count must be a non-negative integer, "
                f"got {self.evidence_count!r}."
            )
        if not isinstance(self.authority, TimestampAuthority):
            raise ValueError(
                f"TemporalConfidence.authority must be a TimestampAuthority, "
                f"got {self.authority!r}."
            )


@dataclass(frozen=True)
class TimelineAnchor:
    """A reference anchor that fixes an event to a known temporal point.

    Anchors link events to shared temporal references (e.g., "Investigation
    started at T+0", "all timestamps normalized to L1 source X"). Used by
    the ordering layer to establish relative positions for events with
    inferred or approximate timestamps.
    """

    anchor_id: str
    anchored_event_id: str
    anchored_epoch_millis: int | None = None
    anchor_type: str = "absolute"
    strength: float = 1.0
    provenance: TimelineProvenance | None = None

    def __post_init__(self) -> None:
        if (
            isinstance(self.strength, bool)
            or not isinstance(self.strength, (int, float))
            or not isfinite(self.strength)
            or not 0.0 <= self.strength <= 1.0
        ):
            raise ValueError(
                f"TimelineAnchor.strength must be a finite number in [0, 1], "
                f"got {self.strength!r}."
            )
        if self.anchored_epoch_millis is not None and (
            not isinstance(self.anchored_epoch_millis, int)
            or isinstance(self.anchored_epoch_millis, bool)
            or self.anchored_epoch_millis < 0
        ):
            raise ValueError(
                "TimelineAnchor.anchored_epoch_millis must be a "
                "non-negative integer when set, "
                f"got {self.anchored_epoch_millis!r}."
            )


@dataclass(frozen=True)
class TimelineSegment:
    """A contiguous slice of timeline bounded by known timestamps.

    Events within a segment share a temporal coherence boundary. Segments
    are used by Chronos-quality signals (INGESTION_GLOSSARY.md:67) to
    indicate where temporal confidence is uniformly high or low.
    """

    segment_id: str
    start_epoch_millis: int | None
    end_epoch_millis: int | None
    resolution: TemporalResolution
    confidence: TemporalConfidence
    event_ids: tuple[str, ...]
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class EventIdentity:
    """The deterministic identity bundle for a temporal event.

    Bundles ``event_id`` and ``canonical_event_id`` so they can be compared,
    validated, and carried through resolution without recomputation.

    The ``timestamp_key`` is the normalized temporal fingerprint used as
    primary identity input (epoch millis for exact; partial-date string for
    partial dates; range start+end for ranges).
    """

    event_id: str
    canonical_event_id: str
    event_type: TemporalEventType
    resolution: TemporalResolution
    timestamp_key: str
    source_ref: str
    evidence_count: int = 0

    def __post_init__(self) -> None:
        if (
            not isinstance(self.evidence_count, int)
            or isinstance(self.evidence_count, bool)
            or self.evidence_count < 0
        ):
            raise ValueError(
                "EventIdentity.evidence_count must be a non-negative integer, "
                f"got {self.evidence_count!r}."
            )


@dataclass(frozen=True)
class TimelineEvent:
    """A candidate temporal event in the investigatory timeline.

    ``event_id`` is deterministic (kind + phase + source_type + timestamp_key
    + source_id). Identity never changes after creation. ``interval``,
    ``temporal_confidence``, and ``provenance`` are attached separately via
    the lifecycle (never mutate in place).
    """

    event_id: str
    source_ref: str
    event_type: TemporalEventType
    timestamp: EventTimestamp
    phase: TemporalPhase = TemporalPhase.SPECIALIST_EXECUTION
    chronos_phase: ChronosPhase = ChronosPhase.NOT_REQUESTED
    interval: EventInterval | None = None
    temporal_confidence: TemporalConfidence | None = None
    status: str = "recorded"
    specialist: str | None = None
    detail: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    provenance: TimelineProvenance | None = None

    def __str__(self) -> str:
        return self.event_id


@dataclass(frozen=True)
class CanonicalTimelineEvent:
    """A canonical, deduplicated temporal event in the engine's timeline.

    ``canonical_event_id`` is derived from the deterministic identity so
    that the same event canonicalizes to one id regardless of source.
    Mirrors SHERLOCK's canonicalization (claimModel.js content-addressing,
    decisionLedgerModel dedup-by-key).
    """

    canonical_event_id: str
    event_id: str
    source_ref: str
    event_type: TemporalEventType
    timestamp: EventTimestamp
    phase: TemporalPhase = TemporalPhase.SPECIALIST_EXECUTION
    chronos_phase: ChronosPhase = ChronosPhase.NOT_REQUESTED
    interval: EventInterval | None = None
    temporal_confidence: TemporalConfidence | None = None
    status: str = "recorded"
    specialist: str | None = None
    detail: str = ""
    exact_duplicate_of: str | None = None
    revision_group_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    provenance: TimelineProvenance | None = None

    def __str__(self) -> str:
        return self.canonical_event_id


__all__ = [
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
]
