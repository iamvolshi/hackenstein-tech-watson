"""Tests for the canon lifecycle: create_event, merge_events, split_event,
update_confidence, attach_provenance, sort_canon, validate.

Pure operations: never mutate; always return new immutable objects.
"""

from __future__ import annotations

import dataclasses

import pytest

from erie.canon.exceptions import (
    CanonIdentityError,
    CanonMergeError,
    CanonSplitError,
    CanonValidationError,
)
from erie.canon.identity import canonical_event_id, event_id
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
    CanonEventConfidence,
    CanonProvenance,
    EventReference,
    EventStatus,
    EvidenceKind,
    TemporalReference,
    TimePrecision,
)
from erie.canon.ordering import OrderDirection


def _ts(epoch: int = 1700000000000) -> TemporalReference:
    return TemporalReference(precision=TimePrecision.EXACT, epoch_millis=epoch)


class TestCreateIdentity:
    def test_returns_event_and_canonical_id(self) -> None:
        ts = _ts(1700000000000)
        eid, cid = create_identity("observation", "Subject entered room", ts)
        assert eid == event_id("observation", "Subject entered room", ts)
        assert cid == canonical_event_id("observation", "Subject entered room", ts)

    def test_empty_description_raises(self) -> None:
        ts = _ts(1700000000000)
        with pytest.raises(CanonIdentityError, match="required"):
            create_identity("observation", "", ts)

    def test_whitespace_description_raises(self) -> None:
        ts = _ts(1700000000000)
        with pytest.raises(CanonIdentityError, match="required"):
            create_identity("observation", "   ", ts)

    def test_invalid_type_raises(self) -> None:
        ts = _ts(1700000000000)
        with pytest.raises(CanonIdentityError, match="Unknown"):
            create_identity("nonexistent", "Event", ts)

    def test_none_temporal_ref(self) -> None:
        eid, cid = create_identity("observation", "Event with unknown time", None)
        assert eid.startswith("event_")
        assert cid.startswith("canon_")


class TestCreateEvent:
    def test_basic_creation(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Subject entered room", temporal_ref=ts)
        assert event.event_id == event_id("observation", "Subject entered room", ts)
        assert event.event_type == "observation"
        assert event.description == "Subject entered room"
        assert event.temporal_ref == ts

    def test_empty_description_raises(self) -> None:
        ts = _ts(1700000000000)
        with pytest.raises(CanonValidationError, match="required"):
            create_event("observation", "", temporal_ref=ts)

    def test_invalid_type_raises(self) -> None:
        ts = _ts(1700000000000)
        with pytest.raises(CanonValidationError, match="Unknown"):
            create_event("nonexistent", "Event", temporal_ref=ts)

    def test_none_temporal_ref(self) -> None:
        event = create_event("observation", "Event with unknown time")
        assert event.temporal_ref is None

    def test_with_confidence(self) -> None:
        ts = _ts(1700000000000)
        conf = CanonEventConfidence(occurrence=0.9)
        event = create_event(
            "observation",
            "Subject entered room",
            temporal_ref=ts,
            confidence=conf,
        )
        assert event.confidence == conf

    def test_with_evidence_refs(self) -> None:
        ts = _ts(1700000000000)
        ref = EventReference(reference_id="ev_1", kind=EvidenceKind.EVIDENCE)
        event = create_event(
            "observation",
            "Subject entered room",
            temporal_ref=ts,
            evidence_refs=(ref,),
        )
        assert len(event.evidence_refs) == 1

    def test_with_provenance(self) -> None:
        ts = _ts(1700000000000)
        prov = CanonProvenance(origin="src", acquisition_method="extraction")
        event = create_event(
            "observation",
            "Subject entered room",
            temporal_ref=ts,
            provenance=prov,
        )
        assert event.provenance == prov

    def test_with_metadata(self) -> None:
        ts = _ts(1700000000000)
        event = create_event(
            "observation",
            "Subject entered room",
            temporal_ref=ts,
            metadata={"key": "value"},
        )
        assert event.metadata == {"key": "value"}

    def test_description_normalized_in_identity(self) -> None:
        ts = _ts(1700000000000)
        event1 = create_event("observation", "Subject entered room", temporal_ref=ts)
        event2 = create_event("observation", "SUBJECT ENTERED ROOM", temporal_ref=ts)
        assert event1.event_id == event2.event_id

    def test_time_span(self) -> None:
        from erie.canon.models import TimeSpan
        span = TimeSpan(start=_ts(1700000000000), end=_ts(17000000001000))
        event = create_event(
            "observation",
            "Multi-temporal event",
            temporal_ref=_ts(1700000000000),
            time_span=span,
        )
        assert event.time_span == span

    def test_immutable(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Event", temporal_ref=ts)
        with pytest.raises(Exception):
            event.description = "Other"  # type: ignore[misc]


class TestCanonicalize:
    def test_basic_canonicalization(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Subject entered room", temporal_ref=ts)
        canonical = canonicalize_canon_event(event)
        assert canonical.canonical_id == canonical_event_id(
            "observation", "Subject entered room", ts
        )
        assert canonical.event_id == event.event_id

    def test_canonical_id_deterministic(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Subject entered room", temporal_ref=ts)
        c1 = canonicalize_canon_event(event)
        c2 = canonicalize_canon_event(event)
        assert c1.canonical_id == c2.canonical_id

    def test_dedup_same_content(self) -> None:
        ts = _ts(1700000000000)
        event1 = create_event("observation", "Subject entered room", temporal_ref=ts)
        event2 = create_event("observation", "SUBJECT ENTERED ROOM", temporal_ref=ts)
        c1 = canonicalize_canon_event(event1)
        c2 = canonicalize_canon_event(event2)
        assert c1.canonical_id == c2.canonical_id

    def test_with_provenance(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Subject entered room", temporal_ref=ts)
        prov = CanonProvenance(origin="src", acquisition_method="extract")
        canonical = canonicalize_canon_event(event, provenance=prov)
        assert canonical.provenance == prov

    def test_self_duplicate_raises(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Subject entered room", temporal_ref=ts)
        cid = canonical_event_id("observation", "Subject entered room", ts)
        with pytest.raises(CanonValidationError, match="duplicate of itself"):
            canonicalize_canon_event(event, is_duplicate_of=cid)

    def test_none_event_raises(self) -> None:
        with pytest.raises(CanonValidationError, match="None"):
            canonicalize_canon_event(None)  # type: ignore[arg-type]

    def test_invalid_duplicate_of_raises(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Subject entered room", temporal_ref=ts)
        with pytest.raises(CanonValidationError, match="must be a 'canon_'"):
            canonicalize_canon_event(event, is_duplicate_of="event_not_canon")

    def test_replaces_temporal_ref(self) -> None:
        ts1 = _ts(1700000000000)
        event = create_event("observation", "Event", temporal_ref=ts1)
        ts2 = _ts(17000001000000)
        canonical = canonicalize_canon_event(event, temporal_ref=ts2)
        assert canonical.temporal_ref == ts2


class TestMergeEvents:
    def test_merge_preserves_identity(self) -> None:
        ts = _ts(1700000000000)
        event_a = create_event("observation", "Subject entered room", temporal_ref=ts)
        event_b = create_event(
            "observation", "SUBJECT ENTERED ROOM", temporal_ref=ts
        )
        merged = merge_events(event_a, event_b)
        assert merged.event_id == event_a.event_id

    def test_merge_unions_evidence_refs(self) -> None:
        ts = _ts(1700000000000)
        ref_a = EventReference(reference_id="ev_1", kind=EvidenceKind.EVIDENCE)
        ref_b = EventReference(reference_id="ev_2", kind=EvidenceKind.EVIDENCE)
        event_a = create_event(
            "observation", "Event", temporal_ref=ts, evidence_refs=(ref_a,)
        )
        event_b = create_event(
            "observation", "Event", temporal_ref=ts, evidence_refs=(ref_b,)
        )
        merged = merge_events(event_a, event_b)
        assert len(merged.evidence_refs) == 2

    def test_merge_dedupes_evidence_refs(self) -> None:
        ts = _ts(1700000000000)
        ref = EventReference(reference_id="ev_1", kind=EvidenceKind.EVIDENCE)
        event_a = create_event(
            "observation", "Event", temporal_ref=ts, evidence_refs=(ref,)
        )
        event_b = create_event(
            "observation", "Event", temporal_ref=ts, evidence_refs=(ref,)
        )
        merged = merge_events(event_a, event_b)
        assert len(merged.evidence_refs) == 1

    def test_merge_different_types_raises(self) -> None:
        ts = _ts(1700000000000)
        event_a = create_event("observation", "Event", temporal_ref=ts)
        event_b = create_event("interaction", "Event", temporal_ref=ts)
        with pytest.raises(CanonMergeError, match="different types"):
            merge_events(event_a, event_b)

    def test_merge_different_descriptions_raises(self) -> None:
        ts = _ts(1700000000000)
        event_a = create_event("observation", "Event A", temporal_ref=ts)
        event_b = create_event("observation", "Event B", temporal_ref=ts)
        with pytest.raises(CanonMergeError, match="different descriptions"):
            merge_events(event_a, event_b)

    def test_merge_records_lineage(self) -> None:
        ts = _ts(1700000000000)
        event_a = create_event("observation", "Event", temporal_ref=ts)
        event_b = create_event("observation", "Event", temporal_ref=ts)
        merged = merge_events(event_a, event_b)
        assert merged.provenance is not None
        assert merged.provenance.merge_lineage == (event_b.event_id,)

    def test_merge_none_raises(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Event", temporal_ref=ts)
        with pytest.raises(CanonMergeError, match="None"):
            merge_events(event, None)  # type: ignore[arg-type]

    def test_merge_confidence_takes_higher(self) -> None:
        ts = _ts(1700000000000)
        event_a = create_event(
            "observation", "Event", temporal_ref=ts,
            confidence=CanonEventConfidence(occurrence=0.3),
        )
        event_b = create_event(
            "observation", "Event", temporal_ref=ts,
            confidence=CanonEventConfidence(occurrence=0.9),
        )
        merged = merge_events(event_a, event_b)
        assert merged.confidence is not None
        assert merged.confidence.occurrence == 0.9

    def test_merge_confidence_none_when_both_none(self) -> None:
        ts = _ts(1700000000000)
        event_a = create_event("observation", "Event", temporal_ref=ts)
        event_b = create_event("observation", "Event", temporal_ref=ts)
        merged = merge_events(event_a, event_b)
        assert merged.confidence is None


class TestSplitEvent:
    def test_split_retains_first(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Composite event", temporal_ref=ts)
        sub_a = create_event("observation", "Part A", temporal_ref=ts)
        sub_b = create_event("observation", "Part B", temporal_ref=ts)
        result = split_event(event, (sub_a, sub_b))
        assert result.event_id == sub_a.event_id

    def test_split_records_lineage(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Composite event", temporal_ref=ts)
        sub_a = create_event("observation", "Part A", temporal_ref=ts)
        result = split_event(event, (sub_a,))
        assert result.provenance is not None
        assert event.event_id in result.provenance.merge_lineage

    def test_split_empty_raises(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Event", temporal_ref=ts)
        with pytest.raises(CanonSplitError, match="at least one"):
            split_event(event, ())

    def test_split_none_event_raises(self) -> None:
        with pytest.raises(CanonSplitError, match="None"):
            split_event(None, ())  # type: ignore[arg-type]

    def test_split_preserves_existing_provenance(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Composite", temporal_ref=ts)
        prov = CanonProvenance(origin="src", acquisition_method="extract")
        sub_a = create_event(
            "observation", "Part A", temporal_ref=ts, provenance=prov,
        )
        result = split_event(event, (sub_a,))
        assert result.provenance is not None
        assert result.provenance.origin == "src"


class TestUpdateConfidence:
    def test_update_occurrence(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Event", temporal_ref=ts)
        updated = update_confidence(event, 0.7)
        assert updated.confidence is not None
        assert updated.confidence.occurrence == 0.7

    def test_update_preserves_event_id(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Event", temporal_ref=ts)
        updated = update_confidence(event, 0.7)
        assert updated.event_id == event.event_id

    def test_update_inherits_from_existing(self) -> None:
        ts = _ts(1700000000000)
        event = create_event(
            "observation", "Event", temporal_ref=ts,
            confidence=CanonEventConfidence(occurrence=0.5, temporal=0.6, ordering=0.7),
        )
        updated = update_confidence(event, 0.8)
        assert updated.confidence is not None
        assert updated.confidence.temporal == 0.6
        assert updated.confidence.ordering == 0.7

    def test_update_level_above_one_raises(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Event", temporal_ref=ts)
        with pytest.raises(ValueError, match="must be in \[0, 1\]"):
            update_confidence(event, 1.5)

    def test_update_level_below_zero_raises(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Event", temporal_ref=ts)
        with pytest.raises(ValueError, match="must be in \[0, 1\]"):
            update_confidence(event, -0.1)

    def test_update_returns_new_event(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Event", temporal_ref=ts)
        updated = update_confidence(event, 0.7)
        assert updated is not event

    def test_update_with_evidence_ids(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Event", temporal_ref=ts)
        updated = update_confidence(event, 0.7, evidence_ids=("ev_new",))
        assert updated.confidence is not None
        assert updated.confidence.evidence_ids == ("ev_new",)


class TestAttachProvenance:
    def test_attach_provenance(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Event", temporal_ref=ts)
        prov = CanonProvenance(origin="src", acquisition_method="extract")
        updated = attach_provenance(event, prov)
        assert updated.provenance == prov

    def test_attach_replaces_existing(self) -> None:
        ts = _ts(1700000000000)
        old_prov = CanonProvenance(origin="old", acquisition_method="old")
        event = create_event(
            "observation", "Event", temporal_ref=ts, provenance=old_prov,
        )
        new_prov = CanonProvenance(origin="new", acquisition_method="new")
        updated = attach_provenance(event, new_prov)
        assert updated.provenance == new_prov

    def test_attach_invalid_provenance_raises(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Event", temporal_ref=ts)
        prov = CanonProvenance(origin="", acquisition_method="")
        with pytest.raises(CanonValidationError, match="origin"):
            attach_provenance(event, prov)

    def test_attach_preserves_event_id(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Event", temporal_ref=ts)
        prov = CanonProvenance(origin="src", acquisition_method="extract")
        updated = attach_provenance(event, prov)
        assert updated.event_id == event.event_id

    def test_rebuild_preserves_status(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Event", temporal_ref=ts)
        retired = dataclasses.replace(event, status=EventStatus.RETIRED)
        prov = CanonProvenance(origin="src", acquisition_method="extract")

        assert update_confidence(retired, 0.9).status == EventStatus.RETIRED
        assert attach_provenance(retired, prov).status == EventStatus.RETIRED
        assert split_event(retired, (retired,)).status == EventStatus.RETIRED


class TestValidate:
    def test_validate_valid_event(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Event", temporal_ref=ts)
        result = validate(event)
        assert result.valid

    def test_validate_canonical_event(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Event", temporal_ref=ts)
        canonical = canonicalize_canon_event(event)
        result = validate(canonical)
        assert result.valid

    def test_validate_none(self) -> None:
        result = validate(None)
        assert not result.valid
        assert any(i.code == "missing_event" for i in result.issues)


class TestSortCanon:
    def test_sort_ascending(self) -> None:
        ts1 = _ts(1700000000000)
        ts2 = _ts(1700000001000)
        event_a = create_event("observation", "Event A", temporal_ref=ts1)
        event_b = create_event("observation", "Event B", temporal_ref=ts2)
        result = sort_canon([event_b, event_a])
        assert result[0].event_id == event_a.event_id
        assert result[1].event_id == event_b.event_id

    def test_sort_descending(self) -> None:
        ts1 = _ts(1700000000000)
        ts2 = _ts(1700000000100000)
        event_a = create_event("observation", "Event A", temporal_ref=ts1)
        event_b = create_event("observation", "Event B", temporal_ref=ts2)
        result = sort_canon([event_a, event_b], direction=OrderDirection.DESCENDING)
        assert result[0].event_id == event_b.event_id

    def test_sort_does_not_mutate_original(self) -> None:
        ts1 = _ts(1700000000000)
        ts2 = _ts(17000000001000)
        event_a = create_event("observation", "Event A", temporal_ref=ts1)
        event_b = create_event("observation", "Event B", temporal_ref=ts2)
        original = [event_b, event_a]
        sort_canon(original)
        assert original[0].event_id == event_b.event_id

    def test_sort_empty(self) -> None:
        assert sort_canon([]) == []


class TestOrderEvents:
    def test_order_returns_result(self) -> None:
        ts1 = _ts(1700000000000)
        ts2 = _ts(17000000001000)
        event_a = create_event("observation", "Event A", temporal_ref=ts1)
        event_b = create_event("observation", "Event B", temporal_ref=ts2)
        result = order_events([event_b, event_a])
        assert result.ordered_ids == (event_a.event_id, event_b.event_id)

    def test_order_conflict_detection(self) -> None:
        ts = _ts(1700000000000)
        event_a = create_event("observation", "Event A", temporal_ref=ts)
        event_b = create_event("observation", "Event B", temporal_ref=ts)
        result = order_events([event_a, event_b], detect_conflicts=True)
        assert len(result.conflicts) == 1

    def test_order_no_conflict_detection(self) -> None:
        ts = _ts(1700000000000)
        event_a = create_event("observation", "Event A", temporal_ref=ts)
        event_b = create_event("observation", "Event B", temporal_ref=ts)
        result = order_events([event_a, event_b], detect_conflicts=False)
        assert result.conflicts == ()
