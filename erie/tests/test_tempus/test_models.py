"""Tests for tempus models (frozen immutability, fields, str)."""

from __future__ import annotations

import pytest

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
    TimelineAnchor,
    TimelineEvent,
    TimelineSegment,
    TimestampAuthority,
)


class TestEventTimestamp:
    def test_is_known_exact(self) -> None:
        ts = EventTimestamp(epoch_millis=1700000000000, resolution=TemporalResolution.EXACT)
        assert ts.is_known

    def test_is_known_unknown(self) -> None:
        ts = EventTimestamp(epoch_millis=None, resolution=TemporalResolution.UNKNOWN)
        assert not ts.is_known

    def test_is_known_range_partial(self) -> None:
        ts = EventTimestamp(
            epoch_millis=None,
            resolution=TemporalResolution.RANGE,
            start_epoch_millis=1000,
            end_epoch_millis=None,
        )
        assert ts.is_known

    def test_is_range(self) -> None:
        ts = EventTimestamp(
            resolution=TemporalResolution.RANGE,
            start_epoch_millis=1000,
            end_epoch_millis=2000,
        )
        assert ts.is_range

    def test_not_range(self) -> None:
        ts = EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT)
        assert not ts.is_range

    def test_primary_epoch_exact(self) -> None:
        ts = EventTimestamp(epoch_millis=1700000000000, resolution=TemporalResolution.EXACT)
        assert ts.primary_epoch_millis == 1700000000000

    def test_primary_epoch_range_start(self) -> None:
        ts = EventTimestamp(
            resolution=TemporalResolution.RANGE,
            start_epoch_millis=1000,
            end_epoch_millis=2000,
        )
        assert ts.primary_epoch_millis == 1000

    def test_immutable(self) -> None:
        ts = EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT)
        with pytest.raises(Exception):
            ts.epoch_millis = 2000  # type: ignore[misc]


class TestEventInterval:
    def test_is_valid_forward(self) -> None:
        interval = EventInterval(
            start=EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT),
            end=EventTimestamp(epoch_millis=2000, resolution=TemporalResolution.EXACT),
        )
        assert interval.is_valid

    def test_is_valid_same(self) -> None:
        interval = EventInterval(
            start=EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT),
            end=EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT),
        )
        assert interval.is_valid

    def test_is_valid_start_after_end(self) -> None:
        interval = EventInterval(
            start=EventTimestamp(epoch_millis=2000, resolution=TemporalResolution.EXACT),
            end=EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT),
        )
        assert not interval.is_valid

    def test_is_valid_partial_start(self) -> None:
        interval = EventInterval(
            start=EventTimestamp(epoch_millis=None, resolution=TemporalResolution.UNKNOWN),
            end=EventTimestamp(epoch_millis=2000, resolution=TemporalResolution.EXACT),
        )
        assert interval.is_valid

    def test_is_valid_open_start_range(self) -> None:
        # An open-ended interval with a known start (RANGE, no end bound) must
        # be valid — mirroring the accepted open-end case and the exact case.
        open_start = EventInterval(
            start=EventTimestamp(
                resolution=TemporalResolution.RANGE, start_epoch_millis=1000,
            ),
            end=EventTimestamp(resolution=TemporalResolution.RANGE),
        )
        assert open_start.is_valid

    def test_immutable(self) -> None:
        interval = EventInterval(
            start=EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT),
            end=EventTimestamp(epoch_millis=2000, resolution=TemporalResolution.EXACT),
        )
        with pytest.raises(Exception):
            interval.duration_ms = 500  # type: ignore[misc]


class TestTemporalConfidence:
    def test_valid(self) -> None:
        tc = TemporalConfidence(level=0.8, authority=TimestampAuthority.L1)
        assert tc.level == 0.8

    def test_invalid_level_high(self) -> None:
        with pytest.raises(ValueError):
            TemporalConfidence(level=1.5)

    def test_invalid_level_low(self) -> None:
        with pytest.raises(ValueError):
            TemporalConfidence(level=-0.1)

    def test_invalid_evidence_count(self) -> None:
        with pytest.raises(ValueError):
            TemporalConfidence(evidence_count=-1)

    def test_immutable(self) -> None:
        tc = TemporalConfidence(level=0.8)
        with pytest.raises(Exception):
            tc.level = 0.9  # type: ignore[misc]


class TestTimelineAnchor:
    def test_valid(self) -> None:
        anchor = TimelineAnchor(
            anchor_id="anchor_1",
            anchored_event_id="event_abc",
            anchored_epoch_millis=1700000000000,
        )
        assert anchor.anchor_id == "anchor_1"

    def test_invalid_strength(self) -> None:
        with pytest.raises(ValueError):
            TimelineAnchor(
                anchor_id="a1",
                anchored_event_id="e1",
                strength=1.5,
            )

    @pytest.mark.parametrize("epoch", [True, -1, 1.5])
    def test_invalid_anchored_epoch_rejected(self, epoch: object) -> None:
        with pytest.raises(ValueError):
            TimelineAnchor(
                anchor_id="a1",
                anchored_event_id="event_1",
                anchored_epoch_millis=epoch,  # type: ignore[arg-type]
            )

    @pytest.mark.parametrize("strength", [True, float("nan"), float("inf")])
    def test_non_finite_or_boolean_strength_invalid(self, strength: object) -> None:
        with pytest.raises(ValueError):
            TimelineAnchor(
                anchor_id="a1",
                anchored_event_id="event_1",
                strength=strength,  # type: ignore[arg-type]
            )


class TestTimelineEvent:
    def test_str_returns_event_id(self) -> None:
        event = TimelineEvent(
            event_id="event_abc",
            source_ref="src_a",
            event_type=TemporalEventType.FINDING,
            timestamp=EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT),
        )
        assert str(event) == "event_abc"

    def test_immutable(self) -> None:
        event = TimelineEvent(
            event_id="event_x",
            source_ref="src_a",
            event_type=TemporalEventType.FINDING,
            timestamp=EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT),
        )
        with pytest.raises(Exception):
            event.source_ref = "changed"  # type: ignore[misc]

    def test_defaults(self) -> None:
        event = TimelineEvent(
            event_id="event_x",
            source_ref="src_a",
            event_type=TemporalEventType.FINDING,
            timestamp=EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT),
        )
        assert event.phase == TemporalPhase.SPECIALIST_EXECUTION
        assert event.chronos_phase == ChronosPhase.NOT_REQUESTED
        assert event.status == "recorded"
        assert event.interval is None
        assert event.temporal_confidence is None


class TestCanonicalTimelineEvent:
    def test_str_returns_canonical_id(self) -> None:
        event = CanonicalTimelineEvent(
            canonical_event_id="canonical_event_abc",
            event_id="event_abc",
            source_ref="src_a",
            event_type=TemporalEventType.FINDING,
            timestamp=EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT),
        )
        assert str(event) == "canonical_event_abc"

    def test_immutable(self) -> None:
        event = CanonicalTimelineEvent(
            canonical_event_id="canonical_event_abc",
            event_id="event_abc",
            source_ref="src_a",
            event_type=TemporalEventType.FINDING,
            timestamp=EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT),
        )
        with pytest.raises(Exception):
            event.canonical_event_id = "changed"  # type: ignore[misc]


class TestChainEntry:
    def test_defaults(self) -> None:
        entry = ChainEntry(stage="ingestion", actor="lestrade")
        assert entry.stage == "ingestion"
        assert entry.actor == "lestrade"
        assert entry.description == ""
        assert entry.occurred_at is None

    def test_immutable(self) -> None:
        entry = ChainEntry(stage="ingestion", actor="lestrade")
        with pytest.raises(Exception):
            entry.stage = "changed"  # type: ignore[misc]


class TestTimelineSegment:
    def test_defaults(self) -> None:
        tc = TemporalConfidence(level=0.9)
        segment = TimelineSegment(
            segment_id="seg_1",
            start_epoch_millis=1000,
            end_epoch_millis=2000,
            resolution=TemporalResolution.EXACT,
            confidence=tc,
            event_ids=(),
        )
        assert segment.metadata == {}

    def test_immutable(self) -> None:
        tc = TemporalConfidence(level=0.9)
        segment = TimelineSegment(
            segment_id="seg_1",
            start_epoch_millis=1000,
            end_epoch_millis=2000,
            resolution=TemporalResolution.EXACT,
            confidence=tc,
            event_ids=(),
        )
        with pytest.raises(Exception):
            segment.event_ids = ()  # type: ignore[misc]
