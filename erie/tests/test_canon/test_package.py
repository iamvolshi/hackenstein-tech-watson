"""Tests for the canon package export surface and integration."""

from __future__ import annotations

from erie.canon import (
    Canon,
    CanonCanonicalizationError,
    CanonConflictError,
    CanonError,
    CanonEvent,
    CanonEventConfidence,
    CanonicalCanonEvent,
    CanonicalEventType,
    CanonIdentityError,
    CanonIdentityProvider,
    CanonMergeError,
    CanonNotFoundError,
    CanonOrderingError,
    CanonProvenance,
    CanonRepository,
    CanonSplitError,
    CanonTemporalError,
    CanonValidationError,
    CanonValidator,
    ChainEntry,
    EventReference,
    EventStatus,
    EvidenceKind,
    OrderDirection,
    OrderingResult,
    OrderKey,
    OrderRelation,
    TemporalConfidenceLevel,
    TemporalReference,
    TimePrecision,
    TimeSpan,
    ValidationIssue,
    ValidationResult,
    attach_provenance,
    canonical_event_id,
    canonicalize_canon_event,
    compare_events,
    create_event,
    create_identity,
    event_id,
    is_valid_canon_event_type,
    merge_events,
    register_canon_event_type,
    sort_canon,
    sort_key_for_event,
    source_order_weight,
    split_event,
    update_confidence,
    validate,
    validate_canon_event,
    validate_canon_event_confidence,
    validate_canon_provenance,
    validate_canonical_canon_event,
    validate_event_reference,
    validate_temporal_reference,
    validate_time_span,
)


class TestPackageExports:
    """Verify all expected symbols are exported from the canon package."""

    def test_models_exported(self) -> None:
        assert CanonEvent is not None
        assert CanonEventConfidence is not None
        assert CanonProvenance is not None
        assert CanonicalCanonEvent is not None
        assert CanonicalEventType is not None
        assert ChainEntry is not None
        assert EvidenceKind is not None
        assert EventReference is not None
        assert EventStatus is not None
        assert TimePrecision is not None
        assert TimeSpan is not None
        assert TemporalConfidenceLevel is not None
        assert TemporalReference is not None
        assert Canon is not None

    def test_identity_functions_exported(self) -> None:
        assert event_id is not None
        assert canonical_event_id is not None
        assert create_identity is not None
        assert register_canon_event_type is not None
        assert is_valid_canon_event_type is not None

    def test_lifecycle_functions_exported(self) -> None:
        assert create_event is not None
        assert canonicalize_canon_event is not None
        assert merge_events is not None
        assert split_event is not None
        assert update_confidence is not None
        assert attach_provenance is not None
        assert sort_canon is not None
        assert validate is not None

    def test_ordering_exported(self) -> None:
        assert OrderDirection is not None
        assert OrderRelation is not None
        assert OrderKey is not None
        assert OrderingResult is not None
        assert compare_events is not None
        assert sort_key_for_event is not None
        assert source_order_weight is not None

    def test_validation_exported(self) -> None:
        assert ValidationIssue is not None
        assert ValidationResult is not None
        assert validate_canon_event is not None
        assert validate_canonical_canon_event is not None
        assert validate_temporal_reference is not None
        assert validate_time_span is not None
        assert validate_canon_event_confidence is not None
        assert validate_event_reference is not None
        assert validate_canon_provenance is not None

    def test_contracts_exported(self) -> None:
        assert CanonRepository is not None
        assert CanonValidator is not None
        assert CanonIdentityProvider is not None

    def test_exceptions_exported(self) -> None:
        assert CanonError is not None
        assert CanonValidationError is not None
        assert CanonMergeError is not None
        assert CanonSplitError is not None
        assert CanonIdentityError is not None
        assert CanonConflictError is not None
        assert CanonNotFoundError is not None
        assert CanonOrderingError is not None
        assert CanonTemporalError is not None
        assert CanonCanonicalizationError is not None

    def test_end_to_end_integration(self) -> None:
        """Full lifecycle: create, canonicalize, validate, sort."""
        ts1 = TimePrecision.EXACT
        ts_ref = TemporalReference(precision=ts1, epoch_millis=1700000000000)
        ts_ref2 = TemporalReference(precision=ts1, epoch_millis=17000000001000)

        event_a = create_event("observation", "Subject entered room", temporal_ref=ts_ref)
        event_b = create_event("interaction", "Subject spoke to agent", temporal_ref=ts_ref2)

        canonical_a = canonicalize_canon_event(event_a)

        assert validate(event_a).valid
        assert validate(canonical_a).valid

        sorted_events = sort_canon([event_b, event_a])
        assert sorted_events[0].event_id == event_a.event_id
        assert sorted_events[1].event_id == event_b.event_id
