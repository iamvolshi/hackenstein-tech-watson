"""Tests for deterministic temporal ordering.

Ordering never depends on insertion order, runtime state, storage id,
or UUID (OCME-012 §Ordering).
"""

from __future__ import annotations

import pytest

from erie.tempus.models import (
    EventTimestamp,
    TemporalConfidence,
    TemporalEventType,
    TemporalResolution,
    TimelineEvent,
    TimestampAuthority,
)
from erie.tempus.ordering import (
    OrderDirection,
    OrderingResult,
    OrderKey,
    normalize_events,
    order_events,
    sort_key_for_event,
)


def _make_event(
    event_type: TemporalEventType = TemporalEventType.FINDING,
    epoch_millis: int | None = 1_700_000_000_000,
    resolution: TemporalResolution = TemporalResolution.EXACT,
    source_ref: str = "src_a",
    event_id_override: str | None = None,
    confidence: float | None = None,
) -> TimelineEvent:
    ts = EventTimestamp(
        epoch_millis=epoch_millis,
        resolution=resolution,
    )
    eid = event_id_override or f"event_{event_type.value}_{epoch_millis}_{source_ref}"
    tc = None
    if confidence is not None:
        tc = TemporalConfidence(level=confidence, authority=TimestampAuthority.L1)
    return TimelineEvent(
        event_id=eid,
        source_ref=source_ref,
        event_type=event_type,
        timestamp=ts,
        temporal_confidence=tc,
    )


class TestSortKey:
    def test_sort_key_exact(self) -> None:
        event = _make_event(epoch_millis=1_000)
        key = sort_key_for_event(event)
        assert key.epoch_millis == 1_000

    def test_sort_key_unknown_sentinel(self) -> None:
        ts = EventTimestamp(epoch_millis=None, resolution=TemporalResolution.UNKNOWN)
        event = TimelineEvent(
            event_id="event_x",
            source_ref="src",
            event_type=TemporalEventType.FINDING,
            timestamp=ts,
        )
        key = sort_key_for_event(event)
        assert key.epoch_millis == 2_000_000_000_000

    def test_known_timestamp_can_equal_unknown_sentinel(self) -> None:
        event = _make_event(epoch_millis=2_000_000_000_000)
        key = sort_key_for_event(event)

        assert key.epoch_millis == 2_000_000_000_000
        assert not key.is_unknown

    def test_sort_key_confidence(self) -> None:
        event = _make_event(confidence=0.5)
        key = sort_key_for_event(event)
        assert key.confidence_desc == 0.5


class TestOrderEvents:
    def test_empty_list(self) -> None:
        result = order_events([])
        assert result.ordered_ids == ()
        assert result.conflicts == ()

    def test_single_event(self) -> None:
        event = _make_event(epoch_millis=1_000)
        result = order_events([event])
        assert result.ordered_ids == (event.event_id,)

    def test_invalid_direction_is_rejected(self) -> None:
        event = _make_event(epoch_millis=1_000)

        with pytest.raises(ValueError, match="direction"):
            order_events([event], direction="sideways")  # type: ignore[arg-type]

    def test_string_direction_is_normalized(self) -> None:
        event_a = _make_event(epoch_millis=1_000, event_id_override="event_a")
        event_b = _make_event(epoch_millis=2_000, event_id_override="event_b")

        result = order_events([event_a, event_b], direction="descending")  # type: ignore[arg-type]

        assert result.ordered_ids == (event_b.event_id, event_a.event_id)

    def test_chronological_ascending(self) -> None:
        e1 = _make_event(epoch_millis=1_000, event_id_override="event_001")
        e2 = _make_event(epoch_millis=2_000, event_id_override="event_002")
        e3 = _make_event(epoch_millis=3_000, event_id_override="event_003")
        result = order_events([e3, e1, e2])
        assert list(result.ordered_ids) == [
            e1.event_id,
            e2.event_id,
            e3.event_id,
        ]

    def test_large_epoch_values_compare_without_float_overflow(self) -> None:
        earlier = _make_event(
            epoch_millis=10**400,
            event_id_override="event_earlier",
        )
        later = _make_event(
            epoch_millis=10**401,
            event_id_override="event_later",
        )

        result = order_events([earlier, later])

        assert result.ordered_ids == (earlier.event_id, later.event_id)

    def test_chronological_descending(self) -> None:
        e1 = _make_event(epoch_millis=1_000, event_id_override="event_001")
        e2 = _make_event(epoch_millis=2_000, event_id_override="event_002")
        e3 = _make_event(epoch_millis=3_000, event_id_override="event_003")
        result = order_events([e1, e2, e3], direction=OrderDirection.DESCENDING)
        assert list(result.ordered_ids) == [
            e3.event_id,
            e2.event_id,
            e1.event_id,
        ]

    def test_identical_timestamps_tie_break_by_source_order(self) -> None:
        """Same epoch → lower source-order weight sorts first."""
        e_decision = _make_event(
            event_type=TemporalEventType.DECISION,
            epoch_millis=1_000,
            event_id_override="event_decision",
        )
        e_claim = _make_event(
            event_type=TemporalEventType.CLAIM,
            epoch_millis=1_000,
            event_id_override="event_claim",
        )
        result = order_events([e_claim, e_decision])
        assert list(result.ordered_ids) == [e_decision.event_id, e_claim.event_id]

    def test_identical_timestamps_tie_break_by_event_id(self) -> None:
        """Same epoch + same type → lexicographic event_id tie-break."""
        e_a = _make_event(
            epoch_millis=1_000,
            source_ref="src_a",
            event_id_override="event_a",
        )
        e_b = _make_event(
            epoch_millis=1_000,
            source_ref="src_a",
            event_id_override="event_b",
        )
        result = order_events([e_b, e_a])
        assert list(result.ordered_ids) == [e_a.event_id, e_b.event_id]

    def test_conflicting_timestamps_detected(self) -> None:
        e1 = _make_event(epoch_millis=1_000, event_id_override="event_001")
        e2 = _make_event(epoch_millis=1_000, event_id_override="event_002")
        result = order_events([e1, e2], detect_conflicts=True)
        assert len(result.conflicts) == 1
        assert len(result.conflicts[0]) == 2

    def test_future_timestamp_sorts_before_unknown(self) -> None:
        future = _make_event(
            epoch_millis=2_000_000_000_001,
            event_id_override="event_future",
        )
        unknown = _make_event(
            epoch_millis=None,
            resolution=TemporalResolution.UNKNOWN,
            event_id_override="event_unknown",
        )

        result = order_events([unknown, future])

        assert result.ordered_ids == (future.event_id, unknown.event_id)

    def test_known_sentinel_timestamp_is_not_unknown_or_conflictless(self) -> None:
        first = _make_event(
            epoch_millis=2_000_000_000_000,
            event_id_override="event_first",
        )
        second = _make_event(
            epoch_millis=2_000_000_000_000,
            event_id_override="event_second",
        )

        result = order_events([first, second])

        assert result.conflicts == ((first.event_id, second.event_id),)

    def test_unknown_timestamp_sorts_last(self) -> None:
        ts_known = EventTimestamp(epoch_millis=1_000, resolution=TemporalResolution.EXACT)
        ts_unknown = EventTimestamp(epoch_millis=None, resolution=TemporalResolution.UNKNOWN)
        e_known = TimelineEvent(
            event_id="event_known",
            source_ref="src",
            event_type=TemporalEventType.FINDING,
            timestamp=ts_known,
        )
        e_unknown = TimelineEvent(
            event_id="event_unknown",
            source_ref="src",
            event_type=TemporalEventType.FINDING,
            timestamp=ts_unknown,
        )
        result = order_events([e_unknown, e_known])
        assert list(result.ordered_ids) == [e_known.event_id, e_unknown.event_id]

    def test_unknown_timestamp_sorts_last_in_descending(self) -> None:
        """Unknown timestamps sort last regardless of direction."""
        ts_known_a = EventTimestamp(epoch_millis=1_000, resolution=TemporalResolution.EXACT)
        ts_known_b = EventTimestamp(epoch_millis=2_000, resolution=TemporalResolution.EXACT)
        ts_unknown = EventTimestamp(epoch_millis=None, resolution=TemporalResolution.UNKNOWN)
        e_a = TimelineEvent(
            event_id="event_a",
            source_ref="src",
            event_type=TemporalEventType.FINDING,
            timestamp=ts_known_a,
        )
        e_b = TimelineEvent(
            event_id="event_b",
            source_ref="src",
            event_type=TemporalEventType.FINDING,
            timestamp=ts_known_b,
        )
        e_unknown = TimelineEvent(
            event_id="event_unknown",
            source_ref="src",
            event_type=TemporalEventType.FINDING,
            timestamp=ts_unknown,
        )
        result = order_events(
            [e_unknown, e_a, e_b], direction=OrderDirection.DESCENDING
        )
        assert list(result.ordered_ids) == [
            e_b.event_id,
            e_a.event_id,
            e_unknown.event_id,
        ]

    def test_no_conflict_detection(self) -> None:
        e1 = _make_event(epoch_millis=1_000, event_id_override="event_001")
        result = order_events([e1], detect_conflicts=False)
        assert result.conflicts == ()

    def test_does_not_mutate_input(self) -> None:
        e1 = _make_event(epoch_millis=1_000, event_id_override="event_001")
        e2 = _make_event(epoch_millis=2_000, event_id_override="event_002")
        original = [e2, e1]
        order_events(original)
        assert [e.event_id for e in original] == ["event_002", "event_001"]

    def test_returns_new_list(self) -> None:
        events = [_make_event(epoch_millis=1_000, event_id_override="event_001")]
        result = order_events(events)
        assert isinstance(result, OrderingResult)
        assert isinstance(result.ordered_ids, tuple)

    def test_normalize_events(self) -> None:
        events = [_make_event(epoch_millis=1_000), _make_event(epoch_millis=2_000)]
        keys = normalize_events(events)
        assert len(keys) == 2
        assert all(isinstance(k, OrderKey) for k in keys)

    def test_descending_keeps_lexicographic_event_id_tie_break(self) -> None:
        event_a = _make_event(
            epoch_millis=1_000,
            event_id_override="event_a",
        )
        event_b = _make_event(
            epoch_millis=1_000,
            event_id_override="event_b",
        )

        result = order_events(
            [event_b, event_a], direction=OrderDirection.DESCENDING
        )

        assert result.ordered_ids == (event_a.event_id, event_b.event_id)

    def test_descending_tie_break(self) -> None:
        """Descending order still uses source-order weight for same-epoch ties."""
        e_decision = _make_event(
            event_type=TemporalEventType.DECISION,
            epoch_millis=1_000,
            event_id_override="event_decision",
        )
        e_claim = _make_event(
            event_type=TemporalEventType.CLAIM,
            epoch_millis=1_000,
            event_id_override="event_claim",
        )
        result = order_events([e_claim, e_decision], direction=OrderDirection.DESCENDING)
        assert list(result.ordered_ids) == [e_decision.event_id, e_claim.event_id]
