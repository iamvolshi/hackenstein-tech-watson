"""Tests for temporal ordering: before/after/simultaneous/unknown.

Ordering is deterministic — never depends on insertion order, runtime state,
storage id, or UUID (OCME-012 §Ordering).
"""

from __future__ import annotations

import pytest

from erie.canon.models import (
    CanonEvent,
    TemporalReference,
    TimePrecision,
)
from erie.canon.ordering import (
    OrderDirection,
    OrderingResult,
    OrderKey,
    OrderRelation,
    compare_events,
    order_events,
    sort_canon,
    sort_key_for_event,
    source_order_weight,
)


def _ts(epoch: int | None = None, precision: TimePrecision = TimePrecision.EXACT) -> TemporalReference:
    if epoch is None and precision == TimePrecision.UNKNOWN:
        return TemporalReference(precision=TimePrecision.UNKNOWN)
    return TemporalReference(precision=precision, epoch_millis=epoch)


def _event(
    eid: str = "event_abc",
    etype: str = "observation",
    desc: str = "Event",
    ts: TemporalReference | None = None,
) -> CanonEvent:
    return CanonEvent(
        event_id=eid,
        event_type=etype,
        description=desc,
        temporal_ref=ts,
    )


class TestSourceOrderWeight:
    def test_decision_weight(self) -> None:
        assert source_order_weight("decision") == 0

    def test_observation_weight(self) -> None:
        assert source_order_weight("observation") == 1

    def test_interaction_weight(self) -> None:
        assert source_order_weight("interaction") == 2

    def test_unknown_type_weight(self) -> None:
        assert source_order_weight("nonexistent") == 99


class TestSortKey:
    def test_known_timestamp(self) -> None:
        event = _event(ts=_ts(1700000000000))
        key = sort_key_for_event(event)
        assert key.epoch_millis == 1700000000000

    def test_unknown_timestamp_sorts_last(self) -> None:
        event = _event(ts=_ts(None, TimePrecision.UNKNOWN))
        key = sort_key_for_event(event)
        assert key.epoch_millis == 2_000_000_000_000

    def test_confidence_tiebreak(self) -> None:
        from erie.canon.models import CanonEventConfidence
        key_low = sort_key_for_event(
            CanonEvent(
                event_id="event_low",
                event_type="observation",
                description="Low conf",
                temporal_ref=_ts(1700000000000),
                confidence=CanonEventConfidence(occurrence=0.3),
            )
        )
        key_high = sort_key_for_event(
            CanonEvent(
                event_id="event_high",
                event_type="observation",
                description="High conf",
                temporal_ref=_ts(1700000000000),
                confidence=CanonEventConfidence(occurrence=0.9),
            )
        )
        # Higher confidence -> lower confidence_desc -> sorts first
        assert key_high.confidence_desc < key_low.confidence_desc


class TestCompareEvents:
    def test_before(self) -> None:
        a = _event(eid="event_a", ts=_ts(1700000000000))
        b = _event(eid="event_b", ts=_ts(17000000001000))
        assert compare_events(a, b) == OrderRelation.BEFORE

    def test_after(self) -> None:
        a = _event(eid="event_a", ts=_ts(17000000001000))
        b = _event(eid="event_b", ts=_ts(1700000000000))
        assert compare_events(a, b) == OrderRelation.AFTER

    def test_simultaneous_same_epoch(self) -> None:
        a = _event(eid="event_a", ts=_ts(1700000000000))
        b = _event(eid="event_b", ts=_ts(1700000000000))
        assert compare_events(a, b) == OrderRelation.SIMULTANEOUS

    def test_unknown_vs_known(self) -> None:
        a = _event(eid="event_a", ts=_ts(1700000000000))
        b = _event(eid="event_b", ts=_ts(None, TimePrecision.UNKNOWN))
        assert compare_events(a, b) == OrderRelation.UNKNOWN

    def test_both_unknown(self) -> None:
        a = _event(eid="event_a", ts=_ts(None, TimePrecision.UNKNOWN))
        b = _event(eid="event_b", ts=_ts(None, TimePrecision.UNKNOWN))
        assert compare_events(a, b) == OrderRelation.UNKNOWN

    def test_descending_before(self) -> None:
        a = _event(eid="event_a", ts=_ts(1700000000000))
        b = _event(eid="event_b", ts=_ts(17000000001000))
        assert compare_events(a, b, direction=OrderDirection.DESCENDING) == OrderRelation.AFTER


class TestOrderEvents:
    def test_ascending_order(self) -> None:
        events = [
            _event(eid="event_c", ts=_ts(17000000002000)),
            _event(eid="event_a", ts=_ts(1700000000000)),
            _event(eid="event_b", ts=_ts(17000000001000)),
        ]
        result = order_events(events)
        assert result.ordered_ids == ("event_a", "event_b", "event_c")

    def test_descending_order(self) -> None:
        events = [
            _event(eid="event_c", ts=_ts(17000000002000)),
            _event(eid="event_a", ts=_ts(1700000000000)),
            _event(eid="event_b", ts=_ts(17000000001000)),
        ]
        result = order_events(events, direction=OrderDirection.DESCENDING)
        assert result.ordered_ids == ("event_c", "event_b", "event_a")

    def test_unknown_sorts_last(self) -> None:
        events = [
            _event(eid="event_b", ts=_ts(None, TimePrecision.UNKNOWN)),
            _event(eid="event_a", ts=_ts(1700000000000)),
        ]
        result = order_events(events)
        assert result.ordered_ids == ("event_a", "event_b")

    def test_unknown_sorts_last_in_descending(self) -> None:
        """Unknown timestamps sort last regardless of direction."""
        events = [
            _event(eid="event_b", ts=_ts(None, TimePrecision.UNKNOWN)),
            _event(eid="event_a", ts=_ts(1700000000000)),
            _event(eid="event_c", ts=_ts(17000000002000)),
        ]
        result = order_events(events, direction=OrderDirection.DESCENDING)
        assert result.ordered_ids == ("event_c", "event_a", "event_b")

    def test_unknown_between_known_descending(self) -> None:
        """Mixed known/unknown: unknown is last even when inserted first."""
        events = [
            _event(eid="event_b", ts=_ts(None, TimePrecision.UNKNOWN)),
            _event(eid="event_c", ts=_ts(17000000002000)),
            _event(eid="event_a", ts=_ts(1700000000000)),
        ]
        result = order_events(events, direction=OrderDirection.DESCENDING)
        assert result.ordered_ids == ("event_c", "event_a", "event_b")

    def test_unknown_sorts_last_descending_sort_canon(self) -> None:
        events = [
            _event(eid="event_b", ts=_ts(None, TimePrecision.UNKNOWN)),
            _event(eid="event_a", ts=_ts(1700000000000)),
        ]
        result = sort_canon(events, direction=OrderDirection.DESCENDING)
        assert [e.event_id for e in result] == ["event_a", "event_b"]

    def test_conflict_detection(self) -> None:
        events = [
            _event(eid="event_a", ts=_ts(1700000000000)),
            _event(eid="event_b", ts=_ts(1700000000000)),
        ]
        result = order_events(events, detect_conflicts=True)
        assert len(result.conflicts) == 1
        assert "event_a" in result.conflicts[0]
        assert "event_b" in result.conflicts[0]

    def test_no_conflict_detection(self) -> None:
        events = [
            _event(eid="event_a", ts=_ts(1700000000000)),
            _event(eid="event_b", ts=_ts(1700000000000)),
        ]
        result = order_events(events, detect_conflicts=False)
        assert result.conflicts == ()

    def test_empty_list(self) -> None:
        result = order_events([])
        assert result.ordered_ids == ()
        assert result.conflicts == ()

    def test_single_event(self) -> None:
        events = [_event(eid="event_a", ts=_ts(1700000000000))]
        result = order_events(events)
        assert result.ordered_ids == ("event_a",)

    def test_deterministic_same_input(self) -> None:
        events = [
            _event(eid="event_c", ts=_ts(17000000002000)),
            _event(eid="event_a", ts=_ts(1700000000000)),
            _event(eid="event_b", ts=_ts(17000000001000)),
        ]
        r1 = order_events(events)
        r2 = order_events(events)
        assert r1.ordered_ids == r2.ordered_ids

    def test_stable_same_epoch_ordering(self) -> None:
        """Same epoch: higher confidence first, then source weight, then id."""
        from erie.canon.models import CanonEventConfidence
        events = [
            _event(eid="event_a", etype="observation", ts=_ts(1700000000000)),
            _event(
                eid="event_b", etype="observation", ts=_ts(1700000000000),
            ),
        ]
        events[0] = CanonEvent(
            event_id="event_a",
            event_type="observation",
            description="A",
            temporal_ref=_ts(1700000000000),
            confidence=CanonEventConfidence(occurrence=0.5),
        )
        events[1] = CanonEvent(
            event_id="event_b",
            event_type="observation",
            description="B",
            temporal_ref=_ts(1700000000000),
            confidence=CanonEventConfidence(occurrence=0.9),
        )
        result = order_events(events)
        assert result.ordered_ids == ("event_b", "event_a")


class TestSortCanon:
    def test_returns_new_list(self) -> None:
        events = [
            _event(eid="event_b", ts=_ts(17000000001000)),
            _event(eid="event_a", ts=_ts(1700000000000)),
        ]
        result = sort_canon(events)
        assert result is not events
        assert result[0].event_id == "event_a"

    def test_original_unchanged(self) -> None:
        events = [
            _event(eid="event_b", ts=_ts(17000000001000)),
            _event(eid="event_a", ts=_ts(1700000000000)),
        ]
        sort_canon(events)
        assert events[0].event_id == "event_b"

    def test_empty_list(self) -> None:
        assert sort_canon([]) == []

    def test_descending(self) -> None:
        events = [
            _event(eid="event_a", ts=_ts(1700000000000)),
            _event(eid="event_b", ts=_ts(17000000001000)),
        ]
        result = sort_canon(events, direction=OrderDirection.DESCENDING)
        assert result[0].event_id == "event_b"


class TestOrderKey:
    def test_frozen(self) -> None:
        key = OrderKey(
            epoch_millis=1700000000000,
            confidence_desc=0.1,
            source_weight=1,
            event_id="event_a",
        )
        with pytest.raises(Exception):
            key.epoch_millis = 999  # type: ignore[misc]


class TestOrderingResult:
    def test_defaults(self) -> None:
        result = OrderingResult(ordered_ids=())
        assert result.ordered_ids == ()
        assert result.conflicts == ()

    def test_frozen(self) -> None:
        result = OrderingResult(ordered_ids=("a",))
        with pytest.raises(Exception):
            result.ordered_ids = ("b",)  # type: ignore[misc]
