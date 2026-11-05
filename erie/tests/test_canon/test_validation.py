"""Tests for canon-domain validation.

Covers engine invariants: deterministic identity, valid temporal ranges,
confidence bounds, provenance integrity, event type validation.
No storage or infrastructure validation.
"""

from __future__ import annotations

import pytest

from erie.canon.identity import canonical_event_id, event_id
from erie.canon.models import (
    CanonEvent,
    CanonEventConfidence,
    CanonicalCanonEvent,
    CanonProvenance,
    EventReference,
    TemporalReference,
    TimePrecision,
    TimeSpan,
)
from erie.canon.validation import (
    validate_canon_event,
    validate_canon_event_confidence,
    validate_canon_provenance,
    validate_canonical_canon_event,
    validate_event_reference,
    validate_temporal_reference,
    validate_time_span,
)


def _ts(epoch: int = 1700000000000) -> TemporalReference:
    return TemporalReference(precision=TimePrecision.EXACT, epoch_millis=epoch)


def _event(
    eid: str | None = None,
    etype: str = "observation",
    desc: str = "Subject entered room",
    ts: TemporalReference | None = None,
) -> CanonEvent:
    if eid is None:
        eid = event_id(etype, desc, ts or _ts(1700000000000))
    return CanonEvent(
        event_id=eid,
        event_type=etype,
        description=desc,
        temporal_ref=ts,
    )


class TestValidateTemporalReference:
    def test_valid_exact(self) -> None:
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        result = validate_temporal_reference(ts)
        assert result.valid

    def test_valid_unknown(self) -> None:
        ts = TemporalReference(precision=TimePrecision.UNKNOWN)
        result = validate_temporal_reference(ts)
        assert result.valid

    def test_valid_range(self) -> None:
        ts = TemporalReference(
            precision=TimePrecision.RANGE,
            range_start=1700000000000,
            range_end=17000000001000,
        )
        result = validate_temporal_reference(ts)
        assert result.valid

    def test_none_invalid(self) -> None:
        result = validate_temporal_reference(None)
        assert not result.valid
        assert any(i.code == "missing_temporal_reference" for i in result.issues)

    def test_range_start_after_end(self) -> None:
        ts = TemporalReference(
            precision=TimePrecision.RANGE,
            range_start=1700000001000,
            range_end=1700000000000,
        )
        result = validate_temporal_reference(ts)
        assert not result.valid
        assert any(i.code == "range_start_after_end" for i in result.issues)

    def test_range_without_bounds(self) -> None:
        ts = TemporalReference(precision=TimePrecision.RANGE)
        result = validate_temporal_reference(ts)
        assert not result.valid
        assert any(i.code == "range_without_bounds" for i in result.issues)

    def test_unknown_with_epoch(self) -> None:
        ts = TemporalReference(precision=TimePrecision.UNKNOWN, epoch_millis=1700000000000)
        result = validate_temporal_reference(ts)
        assert not result.valid
        assert any(i.code == "unknown_with_epoch" for i in result.issues)

    def test_negative_epoch(self) -> None:
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=-1)
        result = validate_temporal_reference(ts)
        assert not result.valid
        assert any(i.code == "negative_epoch_millis" for i in result.issues)


class TestValidateTimeSpan:
    def test_valid_span(self) -> None:
        span = TimeSpan(
            start=_ts(1700000000000),
            end=_ts(1700000001000),
        )
        result = validate_time_span(span)
        assert result.valid

    def test_none_ok(self) -> None:
        result = validate_time_span(None)
        assert result.valid

    def test_invalid_ordering(self) -> None:
        span = TimeSpan(
            start=_ts(1700000001000),
            end=_ts(1700000000000),
        )
        result = validate_time_span(span)
        assert not result.valid
        assert any(i.code == "span_chronology" for i in result.issues)

    def test_invalid_start(self) -> None:
        """A TimeSpan with an invalid start reference should fail validation."""
        start = TemporalReference(precision=TimePrecision.UNKNOWN, epoch_millis=123)
        span = TimeSpan(
            start=start,
            end=_ts(17000000001000),
        )
        result = validate_time_span(span)
        assert not result.valid
        assert not result.valid


class TestValidateCanonEventConfidence:
    def test_valid(self) -> None:
        conf = CanonEventConfidence(occurrence=0.5, temporal=0.6, ordering=0.7)
        result = validate_canon_event_confidence(conf)
        assert result.valid

    def test_none_ok(self) -> None:
        result = validate_canon_event_confidence(None)
        assert result.valid

    def test_occurrence_out_of_range(self) -> None:
        # CanonEventConfidence has __post_init__ that raises on out-of-range values
        with pytest.raises(ValueError, match="occurrence"):
            CanonEventConfidence(occurrence=1.5)

    def test_occurrence_below_zero(self) -> None:
        with pytest.raises(ValueError):
            CanonEventConfidence(occurrence=-0.1)


class TestValidateEventReference:
    def test_valid(self) -> None:
        ref = EventReference(reference_id="ev_123")
        result = validate_event_reference(ref)
        assert result.valid

    def test_none_invalid(self) -> None:
        result = validate_event_reference(None)
        assert not result.valid

    def test_empty_id_invalid(self) -> None:
        ref = EventReference(reference_id="")
        result = validate_event_reference(ref)
        assert not result.valid
        assert any(i.code == "missing_reference_id" for i in result.issues)

    def test_whitespace_id_invalid(self) -> None:
        ref = EventReference(reference_id="   ")
        result = validate_event_reference(ref)
        assert not result.valid


class TestValidateCanonProvenance:
    def test_valid(self) -> None:
        prov = CanonProvenance(origin="src", acquisition_method="extract")
        result = validate_canon_provenance(prov)
        assert result.valid

    def test_none_ok(self) -> None:
        result = validate_canon_provenance(None)
        assert result.valid

    def test_missing_origin(self) -> None:
        prov = CanonProvenance(origin="  ", acquisition_method="extract")
        result = validate_canon_provenance(prov)
        assert not result.valid
        assert any(i.code == "missing_origin" for i in result.issues)

    def test_missing_acquisition_method(self) -> None:
        prov = CanonProvenance(origin="src", acquisition_method="")
        result = validate_canon_provenance(prov)
        assert not result.valid
        assert any(i.code == "missing_acquisition_method" for i in result.issues)

    def test_confidence_out_of_range(self) -> None:
        with pytest.raises(ValueError):
            CanonProvenance(
                origin="src", acquisition_method="extract", confidence=1.5
            )

    def test_empty_evidence_ref(self) -> None:
        prov = CanonProvenance(
            origin="src",
            acquisition_method="extract",
            evidence_references=("", "valid_ref"),
        )
        result = validate_canon_provenance(prov)
        assert not result.valid
        assert any(i.code == "empty_evidence_ref" for i in result.issues)

    def test_empty_claim_ref(self) -> None:
        prov = CanonProvenance(
            origin="src",
            acquisition_method="extract",
            claim_references=("", "valid_ref"),
        )
        result = validate_canon_provenance(prov)
        assert not result.valid
        assert any(i.code == "empty_claim_ref" for i in result.issues)

    def test_empty_entity_ref(self) -> None:
        prov = CanonProvenance(
            origin="src",
            acquisition_method="extract",
            entity_references=("", "valid_ref"),
        )
        result = validate_canon_provenance(prov)
        assert not result.valid
        assert any(i.code == "empty_entity_ref" for i in result.issues)

    def test_empty_relationship_ref(self) -> None:
        prov = CanonProvenance(
            origin="src",
            acquisition_method="extract",
            relationship_references=("", "valid_ref"),
        )
        result = validate_canon_provenance(prov)
        assert not result.valid
        assert any(i.code == "empty_relationship_ref" for i in result.issues)

    def test_empty_custody_stage(self) -> None:
        from erie.canon.models import ChainEntry
        prov = CanonProvenance(
            origin="src",
            acquisition_method="extract",
            chain_of_custody=(ChainEntry(stage="", actor="wiggins"),),
        )
        result = validate_canon_provenance(prov)
        assert not result.valid
        assert any(i.code == "empty_custody_stage" for i in result.issues)

    def test_empty_custody_actor(self) -> None:
        from erie.canon.models import ChainEntry
        prov = CanonProvenance(
            origin="src",
            acquisition_method="extract",
            chain_of_custody=(ChainEntry(stage="extraction", actor=""),),
        )
        result = validate_canon_provenance(prov)
        assert not result.valid
        assert any(i.code == "empty_custody_actor" for i in result.issues)


class TestValidateCanonEvent:
    def test_valid_event(self) -> None:
        ts = _ts(1700000000000)
        eid = event_id("observation", "Subject entered room", ts)
        event = _event(eid=eid, desc="Subject entered room", ts=ts)
        result = validate_canon_event(event)
        assert result.valid

    def test_none_invalid(self) -> None:
        result = validate_canon_event(None)
        assert not result.valid

    def test_invalid_event_id_prefix(self) -> None:
        event = _event(eid="bad_id", desc="Subject entered room")
        result = validate_canon_event(event)
        assert not result.valid
        assert any(i.code == "invalid_event_id" for i in result.issues)

    def test_missing_description(self) -> None:
        event = _event(desc="", eid="event_abc")
        result = validate_canon_event(event)
        assert not result.valid
        assert any(i.code == "missing_description" for i in result.issues)

    def test_invalid_event_type(self) -> None:
        ts = _ts(1700000000000)
        eid = event_id("observation", "Event", ts)
        event = CanonEvent(
            event_id=eid,
            event_type="nonexistent_type",
            description="Event",
            temporal_ref=ts,
        )
        result = validate_canon_event(event)
        assert not result.valid
        assert any(i.code == "invalid_event_type" for i in result.issues)

    def test_identity_mismatch(self) -> None:
        ts = _ts(1700000000000)
        event = CanonEvent(
            event_id="event_wrong",
            event_type="observation",
            description="Description",
            temporal_ref=ts,
        )
        result = validate_canon_event(event)
        assert not result.valid
        assert any(i.code == "event_id_mismatch" for i in result.issues)

    def test_identity_consistency_match(self) -> None:
        ts = _ts(1700000000000)
        eid = event_id("observation", "Subject entered room", ts)
        event = _event(eid=eid, desc="Subject entered room", ts=ts)
        result = validate_canon_event(event)
        assert result.valid

    def test_invalid_temporal_ref(self) -> None:
        ts = TemporalReference(precision=TimePrecision.UNKNOWN, epoch_millis=123)
        ts2 = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        eid = event_id("observation", "Event", ts2)
        event = CanonEvent(
            event_id=eid,
            event_type="observation",
            description="Event",
            temporal_ref=ts,
        )
        result = validate_canon_event(event)
        assert not result.valid


class TestValidateCanonicalCanonEvent:
    def test_valid_canonical(self) -> None:
        ts = _ts(1700000000000)
        cid = canonical_event_id("observation", "Subject entered room", ts)
        eid = event_id("observation", "Subject entered room", ts)
        canonical = CanonicalCanonEvent(
            canonical_id=cid,
            event_id=eid,
            event_type="observation",
            description="Subject entered room",
            temporal_ref=ts,
        )
        result = validate_canonical_canon_event(canonical)
        assert result.valid

    def test_none_invalid(self) -> None:
        result = validate_canonical_canon_event(None)
        assert not result.valid

    def test_invalid_canonical_id_prefix(self) -> None:
        ts = _ts(1700000000000)
        eid = event_id("observation", "Event", ts)
        canonical = CanonicalCanonEvent(
            canonical_id="bad_prefix",
            event_id=eid,
            event_type="observation",
            description="Event",
            temporal_ref=ts,
        )
        result = validate_canonical_canon_event(canonical)
        assert not result.valid
        assert any(i.code == "invalid_canonical_id" for i in result.issues)

    def test_canonical_id_mismatch(self) -> None:
        ts = _ts(1700000000000)
        eid = event_id("observation", "Event A", ts)
        canonical = CanonicalCanonEvent(
            canonical_id="canon_wrong_id_value",
            event_id=eid,
            event_type="observation",
            description="Event A",
            temporal_ref=ts,
        )
        result = validate_canonical_canon_event(canonical)
        assert not result.valid
        assert any(i.code == "canonical_id_mismatch" for i in result.issues)

    def test_self_duplicate(self) -> None:
        ts = _ts(1700000000000)
        cid = canonical_event_id("observation", "Event", ts)
        eid = event_id("observation", "Event", ts)
        canonical = CanonicalCanonEvent(
            canonical_id=cid,
            event_id=eid,
            event_type="observation",
            description="Event",
            temporal_ref=ts,
            exact_duplicate_of=cid,
        )
        result = validate_canonical_canon_event(canonical)
        assert not result.valid
        assert any(i.code == "self_duplicate" for i in result.issues)

    def test_invalid_duplicate_of(self) -> None:
        ts = _ts(1700000000000)
        cid = canonical_event_id("observation", "Event", ts)
        eid = event_id("observation", "Event", ts)
        canonical = CanonicalCanonEvent(
            canonical_id=cid,
            event_id=eid,
            event_type="observation",
            description="Event",
            temporal_ref=ts,
            exact_duplicate_of="event_not_canon",
        )
        result = validate_canonical_canon_event(canonical)
        assert not result.valid
        assert any(i.code == "invalid_duplicate_of" for i in result.issues)
