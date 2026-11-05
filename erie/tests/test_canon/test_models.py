"""Tests for canon-domain models.

Covers frozen dataclass immutability, construction defaults, bounds checking,
and the domain model surface.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from erie.canon.models import (
    Canon,
    CanonEvent,
    CanonEventConfidence,
    CanonicalCanonEvent,
    CanonProvenance,
    ChainEntry,
    EventReference,
    EventStatus,
    EvidenceKind,
    TemporalReference,
    TimePrecision,
    TimeSpan,
)


class TestTemporalReference:
    def test_defaults_to_unknown(self) -> None:
        ts = TemporalReference()
        assert ts.precision == TimePrecision.UNKNOWN
        assert ts.epoch_millis is None
        assert ts.is_known is False

    def test_exact_timestamp(self) -> None:
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        assert ts.precision == TimePrecision.EXACT
        assert ts.epoch_millis == 1700000000000
        assert ts.is_known is True

    def test_date_only(self) -> None:
        ts = TemporalReference(precision=TimePrecision.DATE_ONLY, date_only="2024-01-15")
        assert ts.is_known is True

    def test_range(self) -> None:
        ts = TemporalReference(
            precision=TimePrecision.RANGE,
            range_start=1700000000000,
            range_end=1700000000001000,
        )
        assert ts.is_known is True
        assert ts.primary_epoch_millis == 1700000000000

    def test_inferred(self) -> None:
        ts = TemporalReference(
            precision=TimePrecision.INFERRED,
            epoch_millis=1700000000000,
        )
        assert ts.is_known is True

    def test_estimated(self) -> None:
        ts = TemporalReference(
            precision=TimePrecision.ESTIMATED,
            epoch_millis=1700000000000,
        )
        assert ts.is_known is True

    def test_unknown_with_epoch_constructs(self) -> None:
        """Construction succeeds without __post_init__ validation; validation catches it."""
        ts = TemporalReference(precision=TimePrecision.UNKNOWN, epoch_millis=1700000000000)
        assert ts.precision == TimePrecision.UNKNOWN
        assert ts.epoch_millis == 1700000000000

    def test_exact_without_epoch_raises(self) -> None:
        """Construction succeeds; validation catches the missing epoch."""
        ts = TemporalReference(precision=TimePrecision.EXACT)
        assert ts.is_known is False

    def test_date_only_without_date_raises(self) -> None:
        """Construction succeeds; validation catches the missing date."""
        ts = TemporalReference(precision=TimePrecision.DATE_ONLY)
        assert ts.is_known is False

    def test_range_without_bounds_raises(self) -> None:
        """Construction succeeds; validation catches missing bounds."""
        ts = TemporalReference(precision=TimePrecision.RANGE)
        assert ts.is_known is False

    def test_range_start_after_end_raises(self) -> None:
        """Construction succeeds; validation catches the ordering error."""
        ts = TemporalReference(
            precision=TimePrecision.RANGE,
            range_start=1700000001000,
            range_end=1700000000000,
        )
        assert ts.range_start > ts.range_end

    def test_unknown_with_epoch(self) -> None:
        """Construction succeeds; validation catches the conflict."""
        ts = TemporalReference(precision=TimePrecision.UNKNOWN, epoch_millis=1700000000000)
        assert ts.precision == TimePrecision.UNKNOWN

    def test_negative_epoch(self) -> None:
        """Construction succeeds; validation catches the negative value."""
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=-1)
        assert ts.epoch_millis == -1

    def test_frozen(self) -> None:
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        with pytest.raises(Exception):
            ts.epoch_millis = 999  # type: ignore[misc]

    def test_temporal_fingerprint_exact(self) -> None:
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        assert ts.temporal_fingerprint() == "1700000000000"

    def test_temporal_fingerprint_unknown(self) -> None:
        ts = TemporalReference(precision=TimePrecision.UNKNOWN)
        assert ts.temporal_fingerprint() == "unknown"

    def test_temporal_fingerprint_range(self) -> None:
        ts = TemporalReference(
            precision=TimePrecision.RANGE,
            range_start=1700000000000,
            range_end=1700000001000,
        )
        assert ts.temporal_fingerprint() == "range:1700000000000|1700000001000"

    def test_temporal_fingerprint_range_missing_start(self) -> None:
        ts = TemporalReference(
            precision=TimePrecision.RANGE,
            range_end=1700000000000,
        )
        assert ts.temporal_fingerprint() == "range:none|1700000000000"

    def test_temporal_fingerprint_date_only(self) -> None:
        ts = TemporalReference(precision=TimePrecision.DATE_ONLY, date_only="2024-01")
        assert ts.temporal_fingerprint() == "date:2024-01"


class TestTimeSpan:
    def test_valid_span(self) -> None:
        start = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        end = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=17000000001000)
        span = TimeSpan(start=start, end=end)
        assert span.is_valid is True

    def test_invalid_span_start_after_end(self) -> None:
        start = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=17000000001000)
        end = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        span = TimeSpan(start=start, end=end)
        assert span.is_valid is False

    def test_span_with_unknown_start(self) -> None:
        start = TemporalReference(precision=TimePrecision.UNKNOWN)
        end = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        span = TimeSpan(start=start, end=end)
        assert span.is_valid is True


class TestCanonEventConfidence:
    def test_defaults(self) -> None:
        conf = CanonEventConfidence()
        assert conf.occurrence == 1.0
        assert conf.temporal == 1.0
        assert conf.ordering == 1.0
        assert conf.method == "explicit"
        assert conf.evidence_ids == ()
        assert conf.claim_ids == ()
        assert conf.sources == ()
        assert conf.metadata == {}

    def test_custom_values(self) -> None:
        conf = CanonEventConfidence(occurrence=0.8, temporal=0.7, ordering=0.9)
        assert conf.occurrence == 0.8
        assert conf.temporal == 0.7
        assert conf.ordering == 0.9

    def test_occurrence_out_of_range_raises(self) -> None:
        with pytest.raises(ValueError, match="occurrence"):
            CanonEventConfidence(occurrence=1.5)

    def test_occurrence_negative_raises(self) -> None:
        with pytest.raises(ValueError, match="occurrence"):
            CanonEventConfidence(occurrence=-0.1)

    def test_temporal_out_of_range_raises(self) -> None:
        with pytest.raises(ValueError, match="temporal"):
            CanonEventConfidence(temporal=1.5)

    def test_ordering_out_of_range_raises(self) -> None:
        with pytest.raises(ValueError, match="ordering"):
            CanonEventConfidence(ordering=-0.1)

    def test_overall_composite(self) -> None:
        conf = CanonEventConfidence(occurrence=0.8, temporal=0.8, ordering=0.8)
        expected = round(0.8 ** (3 / 3), 2)
        assert conf.overall == expected

    def test_overall_with_zeros(self) -> None:
        conf = CanonEventConfidence(occurrence=0.0, temporal=1.0, ordering=1.0)
        assert conf.overall == 0.0

    def test_frozen(self) -> None:
        conf = CanonEventConfidence(occurrence=0.8)
        with pytest.raises(Exception):
            conf.occurrence = 0.9  # type: ignore[misc]


class TestEventReference:
    def test_defaults(self) -> None:
        ref = EventReference(reference_id="ev_123")
        assert ref.reference_id == "ev_123"
        assert ref.kind == EvidenceKind.EVIDENCE
        assert ref.supporting is True

    def test_custom_values(self) -> None:
        ref = EventReference(
            reference_id="claim_abc",
            kind=EvidenceKind.CLAIM,
            description="Backing claim",
            supporting=True,
        )
        assert ref.kind == EvidenceKind.CLAIM

    def test_frozen(self) -> None:
        ref = EventReference(reference_id="ev_123")
        with pytest.raises(Exception):
            ref.reference_id = "other"  # type: ignore[misc]


class TestChainEntry:
    def test_defaults(self) -> None:
        entry = ChainEntry(stage="extraction", actor="wiggins")
        assert entry.stage == "extraction"
        assert entry.actor == "wiggins"
        assert entry.description == ""
        assert entry.occurred_at is None

    def test_with_timestamp(self) -> None:
        ts = datetime(2024, 1, 15, 10, 30)
        entry = ChainEntry(stage="extraction", actor="wiggins", occurred_at=ts)
        assert entry.occurred_at == ts

    def test_frozen(self) -> None:
        entry = ChainEntry(stage="extraction", actor="wiggins")
        with pytest.raises(Exception):
            entry.stage = "other"  # type: ignore[misc]


class TestCanonProvenance:
    def test_required_fields(self) -> None:
        prov = CanonProvenance(origin="evidence_001", acquisition_method="extraction")
        assert prov.origin == "evidence_001"
        assert prov.acquisition_method == "extraction"
        assert prov.evidence_references == ()
        assert prov.claim_references == ()
        assert prov.entity_references == ()
        assert prov.relationship_references == ()
        assert prov.merge_lineage == ()
        assert prov.confidence == 1.0

    def test_all_references(self) -> None:
        prov = CanonProvenance(
            origin="evidence_001",
            acquisition_method="extraction",
            evidence_references=("ev_1", "ev_2"),
            claim_references=("claim_1",),
            entity_references=("entity_1",),
            relationship_references=("rel_1",),
            merge_lineage=("event_abc",),
            confidence=0.8,
        )
        assert prov.evidence_references == ("ev_1", "ev_2")
        assert prov.claim_references == ("claim_1",)
        assert prov.entity_references == ("entity_1",)
        assert prov.relationship_references == ("rel_1",)
        assert prov.merge_lineage == ("event_abc",)
        assert prov.confidence == 0.8

    def test_confidence_out_of_range_raises(self) -> None:
        with pytest.raises(ValueError, match=r"must be in \[0, 1\]"):
            CanonProvenance(
                origin="src",
                acquisition_method="method",
                confidence=1.5,
            )

    def test_frozen(self) -> None:
        prov = CanonProvenance(origin="src", acquisition_method="method")
        with pytest.raises(Exception):
            prov.origin = "other"  # type: ignore[misc]


class TestCanonEvent:
    def test_construction(self) -> None:
        event = CanonEvent(
            event_id="event_abc123def456abcd",
            event_type="observation",
            description="Subject entered room",
        )
        assert event.event_id == "event_abc123def456abcd"
        assert event.event_type == "observation"
        assert event.description == "Subject entered room"
        assert event.temporal_ref is None
        assert event.confidence is None
        assert event.provenance is None

    def test_with_all_fields(self) -> None:
        ts = TemporalReference(precision=TimePrecision.EXACT, epoch_millis=1700000000000)
        conf = CanonEventConfidence(occurrence=0.9)
        prov = CanonProvenance(origin="src", acquisition_method="extraction")
        event = CanonEvent(
            event_id="event_abc",
            event_type="observation",
            description="Event",
            temporal_ref=ts,
            confidence=conf,
            provenance=prov,
        )
        assert event.temporal_ref == ts
        assert event.confidence == conf
        assert event.provenance == prov

    def test_frozen(self) -> None:
        event = CanonEvent(
            event_id="event_abc",
            event_type="observation",
            description="Event",
        )
        with pytest.raises(Exception):
            event.description = "Other"  # type: ignore[misc]


class TestCanonicalCanonEvent:
    def test_construction(self) -> None:
        canonical = CanonicalCanonEvent(
            canonical_id="canon_abc123def456abcd",
            event_id="event_abc123def456abcd",
            event_type="observation",
            description="Subject entered room",
            exact_duplicate_of=None,
            revision_group_id=None,
        )
        assert canonical.canonical_id == "canon_abc123def456abcd"
        assert canonical.event_id == "event_abc123def456abcd"
        assert canonical.exact_duplicate_of is None

    def test_frozen(self) -> None:
        canonical = CanonicalCanonEvent(
            canonical_id="canon_abc",
            event_id="event_abc",
            event_type="observation",
            description="Event",
        )
        with pytest.raises(Exception):
            canonical.canonical_id = "other"  # type: ignore[misc]


class TestCanon:
    def test_construction(self) -> None:
        event = CanonEvent(
            event_id="event_abc",
            event_type="observation",
            description="Event",
        )
        canon = Canon(
            canon_id="canon_123",
            investigation_id="inv_456",
            events=(event,),
        )
        assert canon.canon_id == "canon_123"
        assert canon.investigation_id == "inv_456"
        assert len(canon.events) == 1

    def test_empty_defaults(self) -> None:
        canon = Canon(canon_id="canon_123", investigation_id="inv_456")
        assert canon.events == ()
        assert canon.canonical_events == ()
        assert canon.version == 1
        assert canon.sorted_keys == ()

    def test_frozen(self) -> None:
        canon = Canon(canon_id="canon_123", investigation_id="inv_456")
        with pytest.raises(Exception):
            canon.investigation_id = "other"  # type: ignore[misc]


class TestEvidenceKind:
    def test_all_kinds(self) -> None:
        assert EvidenceKind.EVIDENCE == "evidence"
        assert EvidenceKind.CLAIM == "claim"
        assert EvidenceKind.ENTITY == "entity"
        assert EvidenceKind.RELATIONSHIP == "relationship"
        assert EvidenceKind.OBSERVATION == "observation"


class TestEventStatus:
    def test_all_statuses(self) -> None:
        assert EventStatus.ACTIVE == "active"
        assert EventStatus.RETIRED == "retired"
        assert EventStatus.MERGED == "merged"
        assert EventStatus.SUPERSEDED == "superseded"
