"""Tests for temporal lifecycle operations.

Covers: create_event, attach_timestamp, attach_provenance, normalize_timestamp,
order_events, canonicalize, immutability (OCME-012 §Lifecycle).
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from erie.tempus.confidence import compute_temporal_confidence
from erie.tempus.exceptions import (
    CanonicalizationError,
    InvalidIntervalError,
    TimelineIdentityError,
    TimelineValidationError,
)
from erie.tempus.identity import (
    canonical_event_id,
    event_from_identity,
    event_id,
    event_identity,
)
from erie.tempus.lifecycle import (
    attach_interval,
    attach_provenance,
    attach_temporal_confidence,
    attach_timestamp,
    canonicalize_timeline_event,
    create_event,
    create_event_identity,
    normalize_timestamp,
    order_events,
    resolve_event,
    reverse_event,
)
from erie.tempus.models import (
    ChronosPhase,
    EventInterval,
    EventTimestamp,
    TemporalConfidence,
    TemporalEventType,
    TemporalResolution,
    TimelineProvenance,
    TimestampAuthority,
)
from erie.tempus.ordering import OrderDirection


def _ts(millis: int = 1_700_000_000_000) -> EventTimestamp:
    return EventTimestamp(epoch_millis=millis, resolution=TemporalResolution.EXACT)


class TestCreateEvent:
    def test_creates_event(self) -> None:
        ts = _ts()
        event = create_event(
            TemporalEventType.FINDING, "src_a", ts
        )
        expected_id = event_id(TemporalEventType.FINDING, "src_a", ts)
        assert event.event_id == expected_id

    def test_deterministic(self) -> None:
        ts = _ts()
        e1 = create_event(TemporalEventType.FINDING, "src_a", ts)
        e2 = create_event(TemporalEventType.FINDING, "src_a", ts)
        assert e1.event_id == e2.event_id

    def test_different_timestamp_different_id(self) -> None:
        e1 = create_event(TemporalEventType.FINDING, "src_a", _ts(1_000))
        e2 = create_event(TemporalEventType.FINDING, "src_a", _ts(2_000))
        assert e1.event_id != e2.event_id

    def test_chronos_phase_default(self) -> None:
        event = create_event(TemporalEventType.FINDING, "src_a", _ts())
        assert event.chronos_phase == ChronosPhase.NOT_REQUESTED

    def test_chronos_phase_set(self) -> None:
        event = create_event(
            TemporalEventType.FINDING,
            "src_a",
            _ts(),
            chronos_phase=ChronosPhase.COMPLETE,
        )
        assert event.chronos_phase == ChronosPhase.COMPLETE

    def test_unknown_timestamp(self) -> None:
        ts = EventTimestamp(epoch_millis=None, resolution=TemporalResolution.UNKNOWN)
        event = create_event(TemporalEventType.FINDING, "src_a", ts)
        assert event.event_id.startswith("event_")

    def test_with_provenance(self) -> None:
        prov = TimelineProvenance(origin="test", creator="analyst", confidence=0.9)
        event = create_event(TemporalEventType.FINDING, "src_a", _ts(), provenance=prov)
        assert event.provenance is not None
        assert event.provenance.origin == "test"

    def test_provenance_metadata_is_copied_at_creation(self) -> None:
        metadata = {"nested": {"source": ["original"]}}
        provenance = TimelineProvenance(
            origin="test",
            creator="analyst",
            metadata=metadata,
        )

        event = create_event(
            TemporalEventType.FINDING,
            "src_a",
            _ts(),
            provenance=provenance,
        )
        metadata["nested"]["source"].append("mutated")

        assert event.provenance is not None
        assert event.provenance.metadata["nested"]["source"] == ["original"]

    def test_lifecycle_copy_does_not_share_provenance_metadata(self) -> None:
        event = create_event(
            TemporalEventType.FINDING,
            "src_a",
            _ts(),
            provenance=TimelineProvenance(
                origin="test",
                creator="analyst",
                metadata={"nested": ["original"]},
            ),
        )

        copied = reverse_event(event)
        event.provenance.metadata["nested"].append("mutated")  # type: ignore[union-attr]

        assert copied.provenance is not None
        assert copied.provenance.metadata["nested"] == ["original"]

    def test_with_confidence(self) -> None:
        tc = compute_temporal_confidence(authority=TimestampAuthority.L1)
        event = create_event(
            TemporalEventType.FINDING, "src_a", _ts(), temporal_confidence=tc
        )
        assert event.temporal_confidence is not None
        assert event.temporal_confidence.level == 0.55


class TestCreateEventIdentity:
    def test_computes_id(self) -> None:
        ts = _ts()
        eid = create_event_identity(TemporalEventType.FINDING, "src_a", ts)
        expected = event_id(TemporalEventType.FINDING, "src_a", ts)
        assert eid == expected


class TestAttachTimestamp:
    def test_same_timestamp_reuses_id(self) -> None:
        event = create_event(TemporalEventType.FINDING, "src_a", _ts())
        ts = _ts()
        updated = attach_timestamp(event, ts)
        assert updated.event_id == event.event_id

    def test_different_timestamp_raises_identity_error(self) -> None:
        event = create_event(TemporalEventType.FINDING, "src_a", _ts())
        new_ts = _ts(2_000)
        with pytest.raises(TimelineIdentityError):
            attach_timestamp(event, new_ts)

    def test_none_timestamp_raises(self) -> None:
        event = create_event(TemporalEventType.FINDING, "src_a", _ts())
        with pytest.raises(TimelineValidationError):
            attach_timestamp(event, None)  # type: ignore[arg-type]


class TestAttachInterval:
    def test_attaches_interval(self) -> None:
        event = create_event(TemporalEventType.FINDING, "src_a", _ts())
        interval = EventInterval(
            start=_ts(1_000),
            end=_ts(2_000),
        )
        updated = attach_interval(event, interval)
        assert updated.interval == interval

    def test_invalid_interval_raises(self) -> None:
        event = create_event(TemporalEventType.FINDING, "src_a", _ts())
        interval = EventInterval(
            start=_ts(2_000),
            end=_ts(1_000),
        )
        with pytest.raises(InvalidIntervalError):
            attach_interval(event, interval)

    def test_does_not_mutate_original(self) -> None:
        event = create_event(TemporalEventType.FINDING, "src_a", _ts())
        interval = EventInterval(start=_ts(1_000), end=_ts(2_000))
        attach_interval(event, interval)
        assert event.interval is None


class TestAttachTemporalConfidence:
    def test_attaches(self) -> None:
        event = create_event(TemporalEventType.FINDING, "src_a", _ts())
        tc = compute_temporal_confidence(authority=TimestampAuthority.L2)
        updated = attach_temporal_confidence(event, tc)
        assert updated.temporal_confidence is not None
        assert updated.temporal_confidence.level == tc.level

    def test_does_not_mutate_original(self) -> None:
        event = create_event(TemporalEventType.FINDING, "src_a", _ts())
        tc = TemporalConfidence(level=0.7)
        attach_temporal_confidence(event, tc)
        assert event.temporal_confidence is None


class TestAttachProvenance:
    def test_attaches(self) -> None:
        event = create_event(TemporalEventType.FINDING, "src_a", _ts())
        prov = TimelineProvenance(origin="test", creator="analyst")
        updated = attach_provenance(event, prov)
        assert updated.provenance is not None
        assert updated.provenance.origin == "test"

    def test_invalid_provenance_raises(self) -> None:
        event = create_event(TemporalEventType.FINDING, "src_a", _ts())
        prov = TimelineProvenance(origin="", creator="analyst")
        with pytest.raises(TimelineValidationError):
            attach_provenance(event, prov)


class TestNormalizeTimestamp:
    def test_from_datetime(self) -> None:
        dt = datetime(2024, 1, 15, 10, 30, 0, tzinfo=timezone.utc)
        ts = normalize_timestamp(dt)
        assert ts.epoch_millis == int(dt.timestamp() * 1000)
        assert ts.resolution == TemporalResolution.EXACT

    def test_naive_datetime_treated_as_utc(self) -> None:
        # A naive datetime (no tzinfo) must be interpreted as UTC, not the
        # host's local timezone — otherwise the resulting epoch (and therefore
        # identity) depends on the machine's TZ setting.
        naive = datetime(2024, 1, 1, 0, 0, 0)
        aware = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
        assert normalize_timestamp(naive).epoch_millis == \
            normalize_timestamp(aware).epoch_millis

    def test_naive_iso_string_treated_as_utc(self) -> None:
        ts = normalize_timestamp("2024-01-01T00:00:00")
        assert ts.epoch_millis == 1704067200000

    def test_far_future_datetime_uses_exact_integer_conversion(self) -> None:
        dt = datetime(9999, 12, 31, 23, 59, 59, 999000, tzinfo=timezone.utc)
        delta = dt - datetime(1970, 1, 1, tzinfo=timezone.utc)
        expected = delta.days * 86_400_000 + delta.seconds * 1_000 + delta.microseconds // 1_000

        assert normalize_timestamp(dt).epoch_millis == expected

    def test_pre_epoch_datetime_is_rejected(self) -> None:
        with pytest.raises(TimelineValidationError, match="non-negative"):
            normalize_timestamp(datetime(1969, 12, 31, 23, 59, 59, tzinfo=timezone.utc))

    def test_from_epoch_millis(self) -> None:
        ts = normalize_timestamp(1_700_000_000_000)
        assert ts.epoch_millis == 1_700_000_000_000

    def test_from_none(self) -> None:
        ts = normalize_timestamp(None)
        assert ts.resolution == TemporalResolution.UNKNOWN
        assert ts.epoch_millis is None

    def test_from_iso_string(self) -> None:
        ts = normalize_timestamp("2024-01-15T10:30:00Z")
        assert ts.epoch_millis is not None

    def test_from_partial_date(self) -> None:
        ts = normalize_timestamp("January 2024")
        assert ts.partial_date == "January 2024"
        assert ts.resolution == TemporalResolution.APPROXIMATE

    def test_negative_raises(self) -> None:
        with pytest.raises(TimelineValidationError):
            normalize_timestamp(-1)


class TestOrderEvents:
    def test_ascending(self) -> None:
        e1 = create_event(TemporalEventType.FINDING, "src_a", _ts(1_000))
        e2 = create_event(TemporalEventType.FINDING, "src_b", _ts(2_000))
        result = order_events([e2, e1])
        assert list(result.ordered_ids) == [e1.event_id, e2.event_id]

    def test_descending(self) -> None:
        e1 = create_event(TemporalEventType.FINDING, "src_a", _ts(1_000))
        e2 = create_event(TemporalEventType.FINDING, "src_b", _ts(2_000))
        result = order_events([e1, e2], direction=OrderDirection.DESCENDING)
        assert list(result.ordered_ids) == [e2.event_id, e1.event_id]


class TestCanonicalizeTimelineEvent:
    def test_canonicalize(self) -> None:
        event = create_event(TemporalEventType.FINDING, "src_a", _ts())
        canonical = canonicalize_timeline_event(event)
        expected_cid = canonical_event_id(event.event_type, event.source_ref, event.timestamp)
        assert canonical.canonical_event_id == expected_cid
        assert canonical.event_id == event.event_id

    def test_idempotent(self) -> None:
        event = create_event(TemporalEventType.FINDING, "src_a", _ts())
        c1 = canonicalize_timeline_event(event)
        c2 = canonicalize_timeline_event(event)
        assert c1.canonical_event_id == c2.canonical_event_id

    def test_self_duplicate_raises(self) -> None:
        event = create_event(TemporalEventType.FINDING, "src_a", _ts())
        cid = canonical_event_id(event.event_type, event.source_ref, event.timestamp)
        with pytest.raises(CanonicalizationError):
            canonicalize_timeline_event(event, is_duplicate_of=cid)

    def test_none_raises(self) -> None:
        with pytest.raises(CanonicalizationError):
            canonicalize_timeline_event(None)  # type: ignore[arg-type]


class TestReverseEvent:
    def test_returns_copy(self) -> None:
        event = create_event(TemporalEventType.FINDING, "src_a", _ts())
        reversed_event = reverse_event(event)
        assert reversed_event.event_id == event.event_id
        assert reversed_event.source_ref == event.source_ref


class TestResolveEvent:
    def test_resolves_attributes(self) -> None:
        event = create_event(TemporalEventType.FINDING, "src_a", _ts())
        tc = TemporalConfidence(level=0.8)
        provenance = TimelineProvenance(origin="resolver", creator="analyst")
        resolved = resolve_event(
            event,
            confidence=tc,
            provenance=provenance,
            status="resolved",
        )
        assert resolved.temporal_confidence is not None
        assert resolved.temporal_confidence.level == 0.8
        assert resolved.status == "resolved"
        assert resolved.provenance is not None
        assert resolved.provenance.origin == "resolver"

    def test_preserves_unset(self) -> None:
        event = create_event(TemporalEventType.FINDING, "src_a", _ts())
        resolved = resolve_event(event)
        assert resolved.status == event.status
        assert resolved.temporal_confidence == event.temporal_confidence


class TestImmutability:
    def test_event_frozen(self) -> None:
        event = create_event(TemporalEventType.FINDING, "src_a", _ts())
        with pytest.raises(Exception):
            event.status = "changed"  # type: ignore[misc]

    def test_timestamp_frozen(self) -> None:
        ts = _ts()
        with pytest.raises(Exception):
            ts.epoch_millis = 999  # type: ignore[misc]

    def test_confidence_frozen(self) -> None:
        tc = TemporalConfidence(level=0.8)
        with pytest.raises(Exception):
            tc.level = 0.9  # type: ignore[misc]


class TestEventFromIdentityMetadataIsolation:
    def test_rejects_identity_for_a_different_timestamp(self) -> None:
        identity = event_identity(
            TemporalEventType.FINDING, "src_a", _ts(1_000)
        )

        with pytest.raises(TimelineValidationError, match="does not match"):
            event_from_identity(identity, _ts(2_000))

    def test_detaches_nested_metadata(self) -> None:
        timestamp = _ts()
        identity = event_identity(TemporalEventType.FINDING, "src_a", timestamp)
        metadata = {"nested": {"tags": ["original"]}}

        event = event_from_identity(identity, timestamp, metadata=metadata)
        event.metadata["nested"]["tags"].append("event")

        assert metadata["nested"]["tags"] == ["original"]


    def test_rebuilds_identity_with_nonzero_evidence_count(self) -> None:
        timestamp = _ts()
        identity = event_identity(
            TemporalEventType.FINDING,
            "src_a",
            timestamp,
            evidence_count=3,
        )

        event = event_from_identity(identity, timestamp)

        assert event.event_id == identity.event_id


class TestMetadataShapeValidation:
    def test_create_event_rejects_non_dict_metadata(self) -> None:
        with pytest.raises(TimelineValidationError, match="metadata"):
            create_event(
                TemporalEventType.FINDING,
                "src_a",
                _ts(),
                metadata=[],  # type: ignore[arg-type]
            )

    def test_event_from_identity_rejects_non_dict_metadata(self) -> None:
        identity = event_identity(TemporalEventType.FINDING, "src_a", _ts())

        with pytest.raises(TimelineValidationError, match="metadata"):
            event_from_identity(identity, _ts(), metadata=[])  # type: ignore[arg-type]

    def test_canonicalize_rejects_non_dict_metadata(self) -> None:
        event = create_event(TemporalEventType.FINDING, "src_a", _ts())

        with pytest.raises(CanonicalizationError, match="metadata"):
            canonicalize_timeline_event(event, metadata=[])  # type: ignore[arg-type]
