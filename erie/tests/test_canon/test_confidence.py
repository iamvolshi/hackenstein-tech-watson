"""Tests for the canon confidence model and update_confidence lifecycle.

Covers:
- CanonEventConfidence model construction/bounds
- update_confidence lifecycle
- confidence inheritance
- immutability
- overall composite
"""

from __future__ import annotations

import pytest

from erie.canon.lifecycle import create_event, update_confidence
from erie.canon.models import (
    CanonEventConfidence,
    TemporalReference,
    TimePrecision,
)


def _ts(epoch: int = 1700000000000) -> TemporalReference:
    return TemporalReference(precision=TimePrecision.EXACT, epoch_millis=epoch)


class TestCanonEventConfidenceModel:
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

    def test_immutable(self) -> None:
        conf = CanonEventConfidence(occurrence=0.8, method="formula")
        with pytest.raises(Exception):
            conf.occurrence = 0.9  # type: ignore[misc]

    def test_occurrence_one_valid(self) -> None:
        conf = CanonEventConfidence(occurrence=1.0)
        assert conf.occurrence == 1.0

    def test_occurrence_zero_valid(self) -> None:
        conf = CanonEventConfidence(occurrence=0.0)
        assert conf.occurrence == 0.0

    def test_occurrence_above_one_raises(self) -> None:
        with pytest.raises(ValueError, match="occurrence"):
            CanonEventConfidence(occurrence=1.01)

    def test_occurrence_below_zero_raises(self) -> None:
        with pytest.raises(ValueError, match="occurrence"):
            CanonEventConfidence(occurrence=-0.01)

    def test_temporal_above_one_raises(self) -> None:
        with pytest.raises(ValueError, match="temporal"):
            CanonEventConfidence(temporal=1.5)

    def test_ordering_below_zero_raises(self) -> None:
        with pytest.raises(ValueError, match="ordering"):
            CanonEventConfidence(ordering=-0.1)

    def test_all_three_bounds_checked(self) -> None:
        with pytest.raises(ValueError):
            CanonEventConfidence(occurrence=1.5, temporal=0.5, ordering=0.5)

    def test_custom_metadata_preserved(self) -> None:
        conf = CanonEventConfidence(
            occurrence=0.8,
            metadata={"key": "value"},
        )
        assert conf.metadata == {"key": "value"}


class TestUpdateConfidence:
    def test_update_occurrence(self) -> None:
        event = create_event(
            "observation",
            "Subject entered room",
            temporal_ref=_ts(1700000000000),
        )
        updated = update_confidence(event, 0.7)
        assert updated.confidence is not None
        assert updated.confidence.occurrence == 0.7
        assert updated.confidence.temporal == 1.0  # inherited default

    def test_update_preserves_event_id(self) -> None:
        event = create_event(
            "observation",
            "Subject entered room",
            temporal_ref=_ts(1700000000000),
        )
        updated = update_confidence(event, 0.7)
        assert updated.event_id == event.event_id

    def test_update_preserves_description(self) -> None:
        event = create_event(
            "observation",
            "Subject entered room",
            temporal_ref=_ts(1700000000000),
        )
        updated = update_confidence(event, 0.7)
        assert updated.description == event.description

    def test_update_inherits_from_existing(self) -> None:
        event = create_event(
            "observation",
            "Subject entered room",
            temporal_ref=_ts(1700000000000),
            confidence=CanonEventConfidence(
                occurrence=0.5,
                temporal=0.6,
                ordering=0.7,
                evidence_ids=("ev_1",),
                claim_ids=("claim_1",),
                sources=("source_a",),
            ),
        )
        updated = update_confidence(event, 0.8)
        assert updated.confidence is not None
        assert updated.confidence.occurrence == 0.8
        assert updated.confidence.temporal == 0.6  # inherited
        assert updated.confidence.ordering == 0.7  # inherited
        assert updated.confidence.evidence_ids == ("ev_1",)  # inherited
        assert updated.confidence.claim_ids == ("claim_1",)  # inherited

    def test_update_with_evidence_ids(self) -> None:
        event = create_event(
            "observation",
            "Subject entered room",
            temporal_ref=_ts(1700000000000),
        )
        updated = update_confidence(
            event,
            0.7,
            evidence_ids=("ev_new",),
        )
        assert updated.confidence is not None
        assert updated.confidence.evidence_ids == ("ev_new",)

    def test_update_with_claim_ids(self) -> None:
        event = create_event(
            "observation",
            "Subject entered room",
            temporal_ref=_ts(1700000000000),
        )
        updated = update_confidence(
            event,
            0.7,
            claim_ids=("claim_a", "claim_b"),
        )
        assert updated.confidence is not None
        assert updated.confidence.claim_ids == ("claim_a", "claim_b")

    def test_update_with_metadata_replaces(self) -> None:
        event = create_event(
            "observation",
            "Subject entered room",
            temporal_ref=_ts(1700000000000),
            confidence=CanonEventConfidence(
                occurrence=0.5,
                metadata={"old": "val"},
            ),
        )
        updated = update_confidence(
            event,
            0.7,
            metadata={"new": "val2"},
        )
        assert updated.confidence is not None
        assert updated.confidence.metadata == {"new": "val2"}

    def test_update_with_method(self) -> None:
        event = create_event(
            "observation",
            "Subject entered room",
            temporal_ref=_ts(1700000000000),
        )
        updated = update_confidence(event, 0.7, method="formula")
        assert updated.confidence is not None
        assert updated.confidence.method == "formula"

    def test_update_with_sources(self) -> None:
        event = create_event(
            "observation",
            "Subject entered room",
            temporal_ref=_ts(1700000000000),
        )
        updated = update_confidence(
            event,
            0.7,
            sources=("source_a",),
        )
        assert updated.confidence is not None
        assert updated.confidence.sources == ("source_a",)

    def test_update_level_zero(self) -> None:
        event = create_event(
            "observation",
            "Subject entered room",
            temporal_ref=_ts(1700000000000),
        )
        updated = update_confidence(event, 0.0)
        assert updated.confidence is not None
        assert updated.confidence.occurrence == 0.0

    def test_update_level_one(self) -> None:
        event = create_event(
            "observation",
            "Subject entered room",
            temporal_ref=_ts(1700000000000),
        )
        updated = update_confidence(event, 1.0)
        assert updated.confidence is not None
        assert updated.confidence.occurrence == 1.0

    def test_update_level_above_one_raises(self) -> None:
        event = create_event(
            "observation",
            "Subject entered room",
            temporal_ref=_ts(1700000000000),
        )
        with pytest.raises(ValueError, match="must be in \[0, 1\]"):
            update_confidence(event, 1.5)

    def test_update_level_below_zero_raises(self) -> None:
        event = create_event(
            "observation",
            "Subject entered room",
            temporal_ref=_ts(1700000000000),
        )
        with pytest.raises(ValueError, match="must be in \[0, 1\]"):
            update_confidence(event, -0.1)

    def test_update_no_existing_confidence(self) -> None:
        event = create_event(
            "observation",
            "Subject entered room",
            temporal_ref=_ts(1700000000000),
        )
        updated = update_confidence(event, 0.5)
        assert updated.confidence is not None
        assert updated.confidence.occurrence == 0.5
        assert updated.confidence.temporal == 1.0  # default
        assert updated.confidence.ordering == 1.0  # default

    def test_update_returns_new_event(self) -> None:
        event = create_event(
            "observation",
            "Subject entered room",
            temporal_ref=_ts(1700000000000),
        )
        updated = update_confidence(event, 0.7)
        assert updated is not event

    def test_update_preserves_temporal_ref(self) -> None:
        ts = _ts(1700000000000)
        event = create_event("observation", "Event", temporal_ref=ts)
        updated = update_confidence(event, 0.7)
        assert updated.temporal_ref == ts

    def test_update_preserves_evidence_refs(self) -> None:
        from erie.canon.models import EventReference, EvidenceKind
        ref = EventReference(reference_id="ev_1", kind=EvidenceKind.EVIDENCE)
        event = create_event(
            "observation",
            "Event",
            temporal_ref=_ts(1700000000000),
            evidence_refs=(ref,),
        )
        updated = update_confidence(event, 0.7)
        assert len(updated.evidence_refs) == 1
        assert updated.evidence_refs[0].reference_id == "ev_1"

    def test_update_preserves_provenance(self) -> None:
        from erie.canon.models import CanonProvenance
        prov = CanonProvenance(origin="src", acquisition_method="extract")
        event = create_event(
            "observation",
            "Event",
            temporal_ref=_ts(1700000000000),
            provenance=prov,
        )
        updated = update_confidence(event, 0.7)
        assert updated.provenance == prov

    def test_update_bidirectional_edge_cases(self) -> None:
        """Test confidence at both boundaries: 0.0 and 1.0."""
        event = create_event(
            "observation",
            "Event",
            temporal_ref=_ts(1700000000000),
        )
        zero = update_confidence(event, 0.0)
        assert zero.confidence.occurrence == 0.0

        one = update_confidence(event, 1.0)
        assert one.confidence.occurrence == 1.0

        half = update_confidence(event, 0.5)
        assert half.confidence.occurrence == 0.5
