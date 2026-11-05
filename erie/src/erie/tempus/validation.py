"""Tempus-domain validation.

Engine invariants only. No storage validation, no Firestore validation, no
network/transport checks. Validation recomputes deterministic identities
from content + type + timestamp and compares them to stored ids (identity
consistency), and checks structural invariants (valid timestamps, interval
ordering, chronology consistency, provenance integrity, confidence bounds).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from math import isfinite

from erie.tempus.identity import (
    canonical_event_id,
    event_id,
    normalize_source_ref,
)
from erie.tempus.models import (
    CanonicalTimelineEvent,
    ChainEntry,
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

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "validate_canonical_timeline_event",
    "validate_event_interval",
    "validate_event_timestamp",
    "validate_temporal_confidence",
    "validate_timeline_event",
    "validate_timeline_provenance",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a temporal object."""

    valid: bool
    issues: tuple[ValidationIssue, ...] = field(default_factory=tuple)

    def __bool__(self) -> bool:
        return self.valid

    @classmethod
    def ok(cls) -> ValidationResult:
        return cls(valid=True)

    @classmethod
    def fail(cls, *issues: ValidationIssue) -> ValidationResult:
        return cls(valid=False, issues=tuple(issues))


def _issue(code: str, message: str) -> ValidationIssue:
    return ValidationIssue(code=code, message=message)


def validate_event_timestamp(ts: EventTimestamp | None) -> ValidationResult:
    """Validate an :class:`EventTimestamp`: resolution, epoch, bounds."""
    if ts is None:
        return ValidationResult.fail(
            _issue("missing_timestamp", "EventTimestamp must not be null.")
        )
    if not isinstance(ts, EventTimestamp):
        return ValidationResult.fail(
            _issue(
                "invalid_timestamp_type",
                f"Expected EventTimestamp, got {type(ts).__name__}.",
            )
        )

    issues: list[ValidationIssue] = []

    if not isinstance(ts.resolution, TemporalResolution):
        issues.append(
            _issue("invalid_resolution", f"Unknown TemporalResolution {ts.resolution!r}.")
        )
    if not isinstance(ts.authority, TimestampAuthority):
        issues.append(
            _issue("invalid_authority", f"Unknown TimestampAuthority {ts.authority!r}.")
        )

    epoch_fields = (
        ("epoch_millis", ts.epoch_millis),
        ("start_epoch_millis", ts.start_epoch_millis),
        ("end_epoch_millis", ts.end_epoch_millis),
    )
    valid_epochs: dict[str, bool] = {}
    for name, value in epoch_fields:
        if value is None:
            valid_epochs[name] = False
        elif not isinstance(value, int) or isinstance(value, bool):
            issues.append(
                _issue(
                    f"invalid_{name}_type",
                    f"{name} must be an integer when set, got {type(value).__name__}.",
                )
            )
            valid_epochs[name] = False
        elif value < 0:
            code = "negative_epoch_millis" if name == "epoch_millis" else f"negative_{name}"
            issues.append(
                _issue(code, f"{name} must be non-negative, got {value}.")
            )
            valid_epochs[name] = False
        else:
            valid_epochs[name] = True

    if (
        isinstance(ts.confidence, bool)
        or not isinstance(ts.confidence, (int, float))
        or not isfinite(ts.confidence)
        or not 0.0 <= ts.confidence <= 1.0
    ):
        issues.append(
            _issue(
                "timestamp_confidence_out_of_range",
                "EventTimestamp.confidence must be a finite number in [0, 1].",
            )
        )

    if ts.resolution == TemporalResolution.UNKNOWN:
        if ts.epoch_millis is not None or ts.partial_date is not None:
            issues.append(
                _issue(
                    "unknown_timestamp_conflict",
                    "UNKNOWN resolution timestamps must not have an epoch_millis or partial_date.",
                )
            )

    if ts.resolution == TemporalResolution.RANGE:
        if (
            valid_epochs["start_epoch_millis"]
            and valid_epochs["end_epoch_millis"]
            and ts.start_epoch_millis is not None
            and ts.end_epoch_millis is not None
            and ts.start_epoch_millis > ts.end_epoch_millis
        ):
            issues.append(
                _issue(
                    "range_start_after_end",
                    f"Range start ({ts.start_epoch_millis}) is after end ({ts.end_epoch_millis}).",
                )
            )
        if ts.epoch_millis is not None:
            issues.append(
                _issue(
                    "range_with_point_epoch",
                    "RANGE resolution timestamps must not have epoch_millis set.",
                )
            )
    elif ts.start_epoch_millis is not None or ts.end_epoch_millis is not None:
        issues.append(
            _issue(
                "range_bounds_on_non_range",
                "Only RANGE resolution timestamps may carry range bounds.",
            )
        )

    if ts.partial_date is not None and (
        not isinstance(ts.partial_date, str) or not ts.partial_date.strip()
    ):
        issues.append(
            _issue("empty_partial_date", "partial_date must be a non-empty string when set.")
        )

    if ts.timezone is not None and not isinstance(ts.timezone, str):
        issues.append(
            _issue("invalid_timezone", f"timezone must be a string, got {type(ts.timezone).__name__}.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_event_interval(interval: EventInterval | None) -> ValidationResult:
    """Validate an :class:`EventInterval`: endpoint consistency, ordering."""
    if interval is None:
        return ValidationResult.ok()
    if not isinstance(interval, EventInterval):
        return ValidationResult.fail(
            _issue(
                "invalid_interval_type",
                f"Expected EventInterval, got {type(interval).__name__}.",
            )
        )

    issues: list[ValidationIssue] = []

    start_result = validate_event_timestamp(interval.start)
    end_result = validate_event_timestamp(interval.end)
    for issue in start_result.issues:
        issues.append(_issue(issue.code, f"Interval.start: {issue.message}"))
    for issue in end_result.issues:
        issues.append(_issue(issue.code, f"Interval.end: {issue.message}"))

    if start_result.valid and end_result.valid and not interval.is_valid:
        issues.append(
            _issue(
                "interval_chronology",
                "Interval start must not be after end (chronology consistency).",
            )
        )

    if interval.duration_ms is not None:
        if (
            not isinstance(interval.duration_ms, int)
            or isinstance(interval.duration_ms, bool)
        ):
            issues.append(
                _issue(
                    "invalid_duration_type",
                    "duration_ms must be an integer when set.",
                )
            )
        elif interval.duration_ms < 0:
            issues.append(
                _issue(
                    "negative_duration",
                    f"duration_ms must be non-negative, got {interval.duration_ms}.",
                )
            )
        elif (
            start_result.valid
            and end_result.valid
            and interval.start.resolution == TemporalResolution.EXACT
            and interval.end.resolution == TemporalResolution.EXACT
            and interval.start.epoch_millis is not None
            and interval.end.epoch_millis is not None
            and interval.duration_ms
            != interval.end.epoch_millis - interval.start.epoch_millis
        ):
            issues.append(
                _issue(
                    "duration_mismatch",
                    "duration_ms must equal the elapsed milliseconds between "
                    "exact interval endpoints.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_temporal_confidence(
    confidence: TemporalConfidence | None,
) -> ValidationResult:
    """Validate :class:`TemporalConfidence` bounds."""
    if confidence is None:
        return ValidationResult.ok()
    if not isinstance(confidence, TemporalConfidence):
        return ValidationResult.fail(
            _issue(
                "invalid_temporal_confidence_type",
                f"Expected TemporalConfidence, got {type(confidence).__name__}.",
            )
        )

    issues: list[ValidationIssue] = []

    if confidence.level < 0.0 or confidence.level > 1.0:
        issues.append(
            _issue("confidence_level_out_of_range",
                   f"TemporalConfidence.level must be in [0, 1], got {confidence.level}.")
        )
    if confidence.evidence_count < 0:
        issues.append(
            _issue("negative_evidence_count",
                   f"TemporalConfidence.evidence_count must be non-negative, got {confidence.evidence_count}.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_timeline_event(event: TimelineEvent | None) -> ValidationResult:
    """Validate a :class:`TimelineEvent`: identity, timestamp, and invariants."""
    if event is None:
        return ValidationResult.fail(
            _issue("missing_event", "TimelineEvent must not be null.")
        )
    if not isinstance(event, TimelineEvent):
        return ValidationResult.fail(
            _issue("invalid_event_type", f"Expected TimelineEvent, got {type(event).__name__}.")
        )

    issues: list[ValidationIssue] = []

    if not isinstance(event.event_id, str) or not event.event_id.startswith("event_"):
        issues.append(
            _issue("invalid_event_id", "event_id must be a deterministic 'event_' id.")
        )

    if not isinstance(event.metadata, dict):
        issues.append(_issue("invalid_metadata", "TimelineEvent.metadata must be a dictionary."))

    ts_result = validate_event_timestamp(event.timestamp)
    issues.extend(ts_result.issues)

    iv_result = validate_event_interval(event.interval)
    for issue in iv_result.issues:
        issues.append(_issue(issue.code, f"Interval: {issue.message}"))

    conf_result = validate_temporal_confidence(event.temporal_confidence)
    issues.extend(conf_result.issues)

    if not isinstance(event.phase, TemporalPhase):
        issues.append(
            _issue("invalid_phase", f"Unknown temporal phase {event.phase!r}.")
        )
    if not isinstance(event.chronos_phase, ChronosPhase):
        issues.append(
            _issue("invalid_chronos_phase", f"Unknown Chronos phase {event.chronos_phase!r}.")
        )

    valid_event_type = isinstance(event.event_type, TemporalEventType)
    if not valid_event_type:
        issues.append(
            _issue("invalid_event_type", f"Unknown event type {event.event_type!r}.")
        )

    valid_source = isinstance(event.source_ref, str) and bool(
        normalize_source_ref(event.source_ref)
    )
    if not isinstance(event.source_ref, str):
        issues.append(
            _issue(
                "invalid_source_ref_type",
                f"event source_ref must be a string, got {type(event.source_ref).__name__}.",
            )
        )
    elif not valid_source:
        issues.append(
            _issue("empty_source_ref", "event source_ref must not be empty after normalization.")
        )

    if valid_event_type and valid_source and ts_result.valid:
        expected_id = event_id(event.event_type, event.source_ref, event.timestamp)
        if event.event_id != expected_id:
            issues.append(
                _issue(
                    "event_id_mismatch",
                    f"event_id {event.event_id!r} does not match "
                    f"deterministic id {expected_id!r}.",
                )
            )

    if event.provenance is not None:
        prov_result = validate_timeline_provenance(event.provenance)
        for issue in prov_result.issues:
            issues.append(_issue(issue.code, f"Provenance: {issue.message}"))

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_canonical_timeline_event(
    canonical: CanonicalTimelineEvent | None,
) -> ValidationResult:
    """Validate a :class:`CanonicalTimelineEvent`: canonical id, dedup lineage."""
    if canonical is None:
        return ValidationResult.fail(
            _issue("missing_canonical_event", "CanonicalTimelineEvent must not be null.")
        )
    if not isinstance(canonical, CanonicalTimelineEvent):
        return ValidationResult.fail(
            _issue(
                "invalid_canonical_event_type",
                f"Expected CanonicalTimelineEvent, got {type(canonical).__name__}.",
            )
        )

    issues: list[ValidationIssue] = []

    if (
        not isinstance(canonical.canonical_event_id, str)
        or not canonical.canonical_event_id.startswith("canonical_event_")
    ):
        issues.append(
            _issue(
                "invalid_canonical_id",
                "canonical_event_id must be a deterministic 'canonical_event_' id.",
            )
        )

    if not isinstance(canonical.event_id, str) or not canonical.event_id.startswith("event_"):
        issues.append(
            _issue("invalid_event_id", "event_id must be a deterministic 'event_' id.")
        )

    if not isinstance(canonical.metadata, dict):
        issues.append(
            _issue("invalid_metadata", "CanonicalTimelineEvent.metadata must be a dictionary.")
        )

    ts_result = validate_event_timestamp(canonical.timestamp)
    issues.extend(ts_result.issues)

    iv_result = validate_event_interval(canonical.interval)
    for issue in iv_result.issues:
        issues.append(_issue(issue.code, f"Interval: {issue.message}"))

    if not isinstance(canonical.phase, TemporalPhase):
        issues.append(
            _issue("invalid_phase", f"Unknown temporal phase {canonical.phase!r}.")
        )
    if not isinstance(canonical.chronos_phase, ChronosPhase):
        issues.append(
            _issue("invalid_chronos_phase", f"Unknown Chronos phase {canonical.chronos_phase!r}.")
        )

    conf_result = validate_temporal_confidence(canonical.temporal_confidence)
    issues.extend(conf_result.issues)

    valid_event_type = isinstance(canonical.event_type, TemporalEventType)
    if not valid_event_type:
        issues.append(
            _issue("invalid_event_type", f"Unknown event type {canonical.event_type!r}.")
        )

    valid_source = isinstance(canonical.source_ref, str) and bool(
        normalize_source_ref(canonical.source_ref)
    )
    if not isinstance(canonical.source_ref, str):
        issues.append(
            _issue(
                "invalid_source_ref_type",
                f"event source_ref must be a string, got {type(canonical.source_ref).__name__}.",
            )
        )
    elif not valid_source:
        issues.append(
            _issue("empty_source_ref", "event source_ref must not be empty after normalization.")
        )

    if valid_event_type and valid_source and ts_result.valid:
        expected_canonical_id = canonical_event_id(
            canonical.event_type, canonical.source_ref, canonical.timestamp
        )
        if canonical.canonical_event_id != expected_canonical_id:
            issues.append(
                _issue(
                    "canonical_id_mismatch",
                    f"canonical_event_id {canonical.canonical_event_id!r} does not match "
                    f"deterministic id {expected_canonical_id!r}.",
                )
            )
        expected_event_id = event_id(
            canonical.event_type, canonical.source_ref, canonical.timestamp
        )
        if canonical.event_id != expected_event_id:
            issues.append(
                _issue(
                    "event_id_mismatch",
                    f"event_id {canonical.event_id!r} does not match "
                    f"deterministic id {expected_event_id!r}.",
                )
            )

    if canonical.exact_duplicate_of == canonical.canonical_event_id:
        issues.append(
            _issue("self_duplicate", "Canonical event must not duplicate itself.")
        )

    if canonical.exact_duplicate_of is not None and (
        not isinstance(canonical.exact_duplicate_of, str)
        or not canonical.exact_duplicate_of.startswith("canonical_event_")
    ):
        issues.append(
            _issue("invalid_duplicate_of", "exact_duplicate_of must be a 'canonical_event_' id.")
        )

    if canonical.provenance is not None:
        prov_result = validate_timeline_provenance(canonical.provenance)
        for issue in prov_result.issues:
            issues.append(_issue(issue.code, f"Provenance: {issue.message}"))

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_timeline_provenance(
    provenance: TimelineProvenance | None,
) -> ValidationResult:
    """Validate engine invariants of a :class:`TimelineProvenance`."""
    if provenance is None:
        return ValidationResult.ok()
    if not isinstance(provenance, TimelineProvenance):
        return ValidationResult.fail(
            _issue(
                "invalid_timeline_provenance_type",
                f"Expected TimelineProvenance, got {type(provenance).__name__}.",
            )
        )

    issues: list[ValidationIssue] = []

    if not isinstance(provenance.origin, str) or not provenance.origin.strip():
        issues.append(_issue("missing_origin", "Provenance.origin must be a non-empty string."))

    if not isinstance(provenance.creator, str) or not provenance.creator.strip():
        issues.append(_issue("missing_creator", "Provenance.creator must be a non-empty string."))

    if not isinstance(provenance.authority, TimestampAuthority):
        issues.append(
            _issue("invalid_provenance_authority", "Provenance.authority must be a TimestampAuthority.")
        )

    if not isinstance(provenance.confidence_method, str) or not provenance.confidence_method.strip():
        issues.append(
            _issue("invalid_confidence_method", "Provenance.confidence_method must be a non-empty string.")
        )

    if not isinstance(provenance.derivation_chain, tuple):
        issues.append(
            _issue("invalid_derivation_chain", "Provenance.derivation_chain must be a tuple of strings.")
        )
    else:
        for i, entry in enumerate(provenance.derivation_chain):
            if not isinstance(entry, str) or not entry.strip():
                issues.append(
                    _issue("empty_derivation_ref", f"Derivation chain entry {i} must be a non-empty string.")
                )

    if not isinstance(provenance.metadata, dict):
        issues.append(_issue("invalid_provenance_metadata", "Provenance.metadata must be a dictionary."))

    if not isinstance(provenance.chain_of_custody, tuple):
        issues.append(
            _issue("invalid_chain_of_custody", "Provenance.chain_of_custody must be a tuple of ChainEntry values.")
        )
    else:
        for i, entry in enumerate(provenance.chain_of_custody):
            if not isinstance(entry, ChainEntry):
                issues.append(
                    _issue("invalid_chain_entry", f"Chain-of-custody entry {i} must be a ChainEntry.")
                )
                continue
            if not isinstance(entry.stage, str) or not entry.stage.strip():
                issues.append(_issue("invalid_chain_stage", f"Chain-of-custody entry {i} requires a non-empty stage."))
            if not isinstance(entry.actor, str) or not entry.actor.strip():
                issues.append(_issue("invalid_chain_actor", f"Chain-of-custody entry {i} requires a non-empty actor."))
            if not isinstance(entry.description, str):
                issues.append(_issue("invalid_chain_description", f"Chain-of-custody entry {i} description must be a string."))
            if entry.occurred_at is not None and not isinstance(entry.occurred_at, datetime):
                issues.append(_issue("invalid_chain_timestamp", f"Chain-of-custody entry {i} occurred_at must be a datetime."))
            if not isinstance(entry.metadata, dict):
                issues.append(_issue("invalid_chain_metadata", f"Chain-of-custody entry {i} metadata must be a dictionary."))

    if (
        isinstance(provenance.confidence, bool)
        or not isinstance(provenance.confidence, (int, float))
        or not isfinite(provenance.confidence)
        or not 0.0 <= provenance.confidence <= 1.0
    ):
        issues.append(
            _issue(
                "confidence_out_of_range",
                "Provenance.confidence must be a finite number in [0, 1].",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
