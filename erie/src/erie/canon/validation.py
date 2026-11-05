"""Canon-domain validation.

Engine invariants only. No storage validation, no Firestore validation, no
network/transport checks. Validation recomputes deterministic identities from
content + type + temporal ref and compares them to stored ids (identity
consistency), and checks structural invariants (valid temporal ranges,
confidence bounds, ordering, provenance integrity).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from erie.canon.identity import (
    canonical_event_id as _canonical_event_id,
)
from erie.canon.identity import (
    event_id as _event_id,
)
from erie.canon.identity import (
    normalize_description,
)
from erie.canon.models import (
    CanonEvent,
    CanonEventConfidence,
    CanonicalCanonEvent,
    CanonProvenance,
    EventReference,
    TemporalReference,
    TimePrecision,
    TimeSpan,
    is_valid_canon_event_type,
)

__all__ = [
    "ValidationIssue",
    "ValidationResult",
    "validate_canon_event",
    "validate_canonical_canon_event",
    "validate_temporal_reference",
    "validate_time_span",
    "validate_canon_event_confidence",
    "validate_canon_provenance",
    "validate_event_reference",
]


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation finding."""

    code: str
    message: str


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a canon object."""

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


def validate_temporal_reference(
    ts: TemporalReference | None,
) -> ValidationResult:
    """Validate a :class:`TemporalReference`: precision, epoch, bounds."""
    if ts is None:
        return ValidationResult.fail(
            _issue("missing_temporal_reference", "TemporalReference must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not isinstance(ts.precision, TimePrecision):
        issues.append(
            _issue("invalid_precision", f"Unknown TimePrecision {ts.precision!r}.")
        )

    if ts.epoch_millis is not None and ts.epoch_millis < 0:
        issues.append(
            _issue(
                "negative_epoch_millis",
                f"epoch_millis must be non-negative, got {ts.epoch_millis}.",
            )
        )

    if ts.precision == TimePrecision.RANGE:
        if ts.range_start is None and ts.range_end is None:
            issues.append(
                _issue(
                    "range_without_bounds",
                    "TimePrecision.RANGE requires at least range_start or range_end.",
                )
            )
        if ts.range_start is not None and ts.range_end is not None:
            if ts.range_start > ts.range_end:
                issues.append(
                    _issue(
                        "range_start_after_end",
                        f"Range start ({ts.range_start}) is after "
                        f"end ({ts.range_end}).",
                    )
                )

    if ts.precision == TimePrecision.DATE_ONLY:
        if not ts.date_only:
            issues.append(
                _issue(
                    "missing_date_only",
                    "TimePrecision.DATE_ONLY requires a date_only value.",
                )
            )

    if ts.precision == TimePrecision.UNKNOWN:
        if ts.epoch_millis is not None:
            issues.append(
                _issue(
                    "unknown_with_epoch",
                    "UNKNOWN precision must not carry epoch_millis.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_time_span(span: TimeSpan | None) -> ValidationResult:
    """Validate a :class:`TimeSpan`: endpoint consistency, ordering."""
    if span is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    start_result = validate_temporal_reference(span.start)
    end_result = validate_temporal_reference(span.end)
    for issue in start_result.issues:
        issues.append(_issue(issue.code, f"Span.start: {issue.message}"))
    for issue in end_result.issues:
        issues.append(_issue(issue.code, f"Span.end: {issue.message}"))

    if not span.is_valid:
        issues.append(
            _issue(
                "span_chronology",
                "Time span start must not be after end.",
            )
        )

    if span.duration_ms is not None and span.duration_ms < 0:
        issues.append(
            _issue(
                "negative_duration",
                f"duration_ms must be non-negative, got {span.duration_ms}.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_canon_event_confidence(
    confidence: CanonEventConfidence | None,
) -> ValidationResult:
    """Validate :class:`CanonEventConfidence` bounds."""
    if confidence is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    for name in ("occurrence", "temporal", "ordering"):
        val = getattr(confidence, name)
        if val < 0.0 or val > 1.0:
            issues.append(
                _issue(
                    "confidence_out_of_range",
                    f"CanonEventConfidence.{name} must be in [0, 1], got {val}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_event_reference(ref: EventReference | None) -> ValidationResult:
    """Validate an :class:`EventReference`: id present, kind valid."""
    if ref is None:
        return ValidationResult.fail(
            _issue("missing_reference", "EventReference must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not ref.reference_id or not str(ref.reference_id).strip():
        issues.append(
            _issue("missing_reference_id", "EventReference.reference_id is required.")
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_canon_provenance(
    provenance: CanonProvenance | None,
) -> ValidationResult:
    """Validate engine invariants of a :class:`CanonProvenance`."""
    if provenance is None:
        return ValidationResult.ok()

    issues: list[ValidationIssue] = []

    if not provenance.origin or not str(provenance.origin).strip():
        issues.append(_issue("missing_origin", "Provenance.origin is required."))

    if not provenance.acquisition_method or not str(provenance.acquisition_method).strip():
        issues.append(
            _issue("missing_acquisition_method", "Provenance.acquisition_method is required.")
        )

    if provenance.confidence < 0.0 or provenance.confidence > 1.0:
        issues.append(
            _issue("confidence_out_of_range", "Provenance.confidence must be in [0, 1].")
        )

    for i, entry in enumerate(provenance.chain_of_custody):
        if not entry.stage or not str(entry.stage).strip():
            issues.append(
                _issue(
                    "empty_custody_stage",
                    f"ChainEntry {i} has an empty stage.",
                )
            )
        if not entry.actor or not str(entry.actor).strip():
            issues.append(
                _issue(
                    "empty_custody_actor",
                    f"ChainEntry {i} has an empty actor.",
                )
            )

    for i, ref in enumerate(provenance.evidence_references):
        if not ref or not str(ref).strip():
            issues.append(
                _issue(
                    "empty_evidence_ref",
                    f"Evidence reference {i} is empty.",
                )
            )

    for i, ref in enumerate(provenance.claim_references):
        if not ref or not str(ref).strip():
            issues.append(
                _issue(
                    "empty_claim_ref",
                    f"Claim reference {i} is empty.",
                )
            )

    for i, ref in enumerate(provenance.entity_references):
        if not ref or not str(ref).strip():
            issues.append(
                _issue(
                    "empty_entity_ref",
                    f"Entity reference {i} is empty.",
                )
            )

    for i, ref in enumerate(provenance.relationship_references):
        if not ref or not str(ref).strip():
            issues.append(
                _issue(
                    "empty_relationship_ref",
                    f"Relationship reference {i} is empty.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_canon_event(event: CanonEvent | None) -> ValidationResult:
    """Validate a :class:`CanonEvent`: identity, temporal, and invariants."""
    if event is None:
        return ValidationResult.fail(
            _issue("missing_event", "CanonEvent must not be null.")
        )

    issues: list[ValidationIssue] = []

    # Required id prefix.
    if not event.event_id or not event.event_id.startswith("event_"):
        issues.append(
            _issue("invalid_event_id", "event_id must be a deterministic 'event_' id.")
        )

    # Description must be stable (non-empty after normalization).
    if not normalize_description(event.description):
        issues.append(
            _issue("missing_description", "CanonEvent.description is required.")
        )

    # Event type must be valid (built-in or registered).
    if not is_valid_canon_event_type(event.event_type):
        issues.append(
            _issue(
                "invalid_event_type",
                f"Unknown event type {event.event_type!r}. "
                "Register it with register_canon_event_type first.",
            )
        )

    # Temporal reference validation — None is valid (unknown time).
    if event.temporal_ref is not None:
        ts_result = validate_temporal_reference(event.temporal_ref)
        for issue in ts_result.issues:
            issues.append(issue)

    # Time span validation.
    span_result = validate_time_span(event.time_span)
    for issue in span_result.issues:
        issues.append(_issue(issue.code, f"TimeSpan: {issue.message}"))

    # Confidence validation.
    conf_result = validate_canon_event_confidence(event.confidence)
    for issue in conf_result.issues:
        issues.append(issue)

    # Provenance validation.
    prov_result = validate_canon_provenance(event.provenance)
    for issue in prov_result.issues:
        issues.append(issue)

    # Validate each event reference.
    for i, ref in enumerate(event.evidence_refs):
        ref_result = validate_event_reference(ref)
        for issue in ref_result.issues:
            issues.append(_issue(issue.code, f"EvidenceRef {i}: {issue.message}"))

    # Identity consistency: event_id must rebuild from content + type + temporal ref.
    if is_valid_canon_event_type(event.event_type) and normalize_description(event.description):
        expected_id = _event_id(
            event.event_type, event.description, event.temporal_ref
        )
        if event.event_id != expected_id:
            issues.append(
                _issue(
                    "event_id_mismatch",
                    f"event_id {event.event_id!r} does not match "
                    f"deterministic id {expected_id!r}.",
                )
            )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))


def validate_canonical_canon_event(
    canonical: CanonicalCanonEvent | None,
) -> ValidationResult:
    """Validate a :class:`CanonicalCanonEvent`: canonical id, dedup lineage."""
    if canonical is None:
        return ValidationResult.fail(
            _issue("missing_canonical_event", "CanonicalCanonEvent must not be null.")
        )

    issues: list[ValidationIssue] = []

    if not canonical.canonical_id or not canonical.canonical_id.startswith("canon_"):
        issues.append(
            _issue(
                "invalid_canonical_id",
                "canonical_id must be a deterministic 'canon_' id.",
            )
        )

    # Canonical id is derived from deterministic identity.
    if (
        is_valid_canon_event_type(canonical.event_type)
        and normalize_description(canonical.description)
    ):
        expected = _canonical_event_id(
            canonical.event_type, canonical.description, canonical.temporal_ref
        )
        if canonical.canonical_id != expected:
            issues.append(
                _issue(
                    "canonical_id_mismatch",
                    f"canonical_id {canonical.canonical_id!r} does not match "
                    f"deterministic id {expected!r}.",
                )
            )

    # event_id must be a valid event_ id.
    if not canonical.event_id or not canonical.event_id.startswith("event_"):
        issues.append(
            _issue("invalid_event_id", "event_id must be a deterministic 'event_' id.")
        )

    # Temporal validation — None is valid (unknown time).
    if canonical.temporal_ref is not None:
        ts_result = validate_temporal_reference(canonical.temporal_ref)
        for issue in ts_result.issues:
            issues.append(issue)

    span_result = validate_time_span(canonical.time_span)
    for issue in span_result.issues:
        issues.append(_issue(issue.code, f"TimeSpan: {issue.message}"))

    # Confidence validation.
    conf_result = validate_canon_event_confidence(canonical.confidence)
    for issue in conf_result.issues:
        issues.append(issue)

    # Provenance validation.
    prov_result = validate_canon_provenance(canonical.provenance)
    for issue in prov_result.issues:
        issues.append(issue)

    # No self-as-exact-duplicate.
    if canonical.exact_duplicate_of == canonical.canonical_id:
        issues.append(
            _issue("self_duplicate", "CanonicalCanonEvent must not duplicate itself.")
        )

    # If declared, exact_duplicate_of must itself be a canon_ id.
    if (
        canonical.exact_duplicate_of is not None
        and not canonical.exact_duplicate_of.startswith("canon_")
    ):
        issues.append(
            _issue("invalid_duplicate_of", "exact_duplicate_of must be a 'canon_' id.")
        )

    # Event type must be valid.
    if not is_valid_canon_event_type(canonical.event_type):
        issues.append(
            _issue(
                "invalid_event_type",
                f"Unknown event type {canonical.event_type!r}.",
            )
        )

    return ValidationResult(valid=len(issues) == 0, issues=tuple(issues))
