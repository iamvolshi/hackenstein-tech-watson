"""Tests for tempus contracts and helper functions."""

from __future__ import annotations

import pytest

from erie.tempus.contracts import (
    TimelineOrderingStrategy,
    TimelineRepository,
    TimelineValidator,
    get_event_by_id,
    insert_canonical_event,
    insert_event,
    is_canonical_event_id,
    is_event_id,
    resolve_canonical_event,
    upsert_canonical_event,
    upsert_event,
)
from erie.tempus.exceptions import (
    TimelineConflictError,
    TimelineIdentityError,
    TimelineNotFoundError,
    TimelineValidationError,
)
from erie.tempus.identity import canonical_event_id
from erie.tempus.lifecycle import create_event
from erie.tempus.models import (
    CanonicalTimelineEvent,
    EventTimestamp,
    TemporalEventType,
    TemporalResolution,
    TimelineEvent,
)
from erie.tempus.ordering import OrderDirection, order_events


class FakeRepo:
    """Minimal in-memory TimelineRepository for testing."""

    def __init__(self) -> None:
        self._events: dict[str, TimelineEvent] = {}
        self._canonicals: dict[str, CanonicalTimelineEvent] = {}

    def get_event_by_id(self, eid: str) -> TimelineEvent | None:
        return self._events.get(eid)

    def upsert_event(self, event: TimelineEvent) -> TimelineEvent:
        self._events[event.event_id] = event
        return event

    def get_canonical_event_by_id(self, cid: str) -> CanonicalTimelineEvent | None:
        return self._canonicals.get(cid)

    def upsert_canonical_event(self, canonical: CanonicalTimelineEvent) -> CanonicalTimelineEvent:
        self._canonicals[canonical.canonical_event_id] = canonical
        return canonical

    def list_canonical_events(
        self,
        *,
        event_type=None,
        phase=None,
        source_ref=None,
        from_epoch_millis=None,
        to_epoch_millis=None,
        limit=None,
        offset=0,
    ) -> tuple[CanonicalTimelineEvent, ...]:
        return tuple(self._canonicals.values())

    def get_anchors(self, *, event_id=None) -> tuple:
        return ()

    def list_segments(self) -> tuple:
        return ()


class TestIsValidEventId:
    def test_valid(self) -> None:
        assert is_event_id("event_abc123")

    def test_invalid_prefix(self) -> None:
        assert not is_event_id("canonical_event_abc")

    def test_empty(self) -> None:
        assert not is_event_id("")


class TestIsCanonicalEventId:
    def test_valid(self) -> None:
        assert is_canonical_event_id("canonical_event_abc123")

    def test_invalid_prefix(self) -> None:
        assert not is_canonical_event_id("event_abc")

    def test_empty(self) -> None:
        assert not is_canonical_event_id("")


class TestGetEventById:
    def test_existing(self) -> None:
        repo = FakeRepo()
        event = create_event(TemporalEventType.FINDING, "src_a", EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT))
        repo.upsert_event(event)
        assert get_event_by_id(repo, event.event_id) is not None

    def test_not_found(self) -> None:
        repo = FakeRepo()
        event = create_event(TemporalEventType.FINDING, "src_a", EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT))
        assert get_event_by_id(repo, event.event_id) is None

    def test_invalid_id_raises(self) -> None:
        repo = FakeRepo()
        with pytest.raises(TimelineIdentityError):
            get_event_by_id(repo, "bad_id")


class TestInsertEvent:
    def test_insert_new(self) -> None:
        repo = FakeRepo()
        event = create_event(TemporalEventType.FINDING, "src_a", EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT))
        result = insert_event(repo, event)
        assert result.event_id == event.event_id

    def test_insert_existing_raises(self) -> None:
        repo = FakeRepo()
        event = create_event(TemporalEventType.FINDING, "src_a", EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT))
        insert_event(repo, event)
        with pytest.raises(TimelineConflictError):
            insert_event(repo, event)


class TestUpsertEvent:
    def test_idempotent(self) -> None:
        repo = FakeRepo()
        event = create_event(TemporalEventType.FINDING, "src_a", EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT))
        upsert_event(repo, event)
        upsert_event(repo, event)
        assert repo.get_event_by_id(event.event_id) is not None

    def test_upsert_rejects_invalid_event_before_storage(self) -> None:
        repo = FakeRepo()
        event = TimelineEvent(
            event_id="event_wrong",
            source_ref="src_a",
            event_type=TemporalEventType.FINDING,
            timestamp=EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT),
        )

        with pytest.raises(TimelineValidationError, match="does not match"):
            upsert_event(repo, event)

        assert repo._events == {}


class TestInsertCanonicalEvent:
    def test_insert_new(self) -> None:
        repo = FakeRepo()
        event = create_event(TemporalEventType.FINDING, "src_a", EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT))
        canonical = CanonicalTimelineEvent(
            canonical_event_id=canonical_event_id(event.event_type, event.source_ref, event.timestamp),
            event_id=event.event_id,
            source_ref=event.source_ref,
            event_type=event.event_type,
            timestamp=event.timestamp,
        )
        result = insert_canonical_event(repo, canonical)
        assert result.canonical_event_id == canonical.canonical_event_id

    def test_insert_existing_raises(self) -> None:
        repo = FakeRepo()
        event = create_event(TemporalEventType.FINDING, "src_a", EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT))
        canonical = CanonicalTimelineEvent(
            canonical_event_id=canonical_event_id(event.event_type, event.source_ref, event.timestamp),
            event_id=event.event_id,
            source_ref=event.source_ref,
            event_type=event.event_type,
            timestamp=event.timestamp,
        )
        insert_canonical_event(repo, canonical)
        with pytest.raises(TimelineConflictError):
            insert_canonical_event(repo, canonical)


class TestResolveCanonicalEvent:
    def test_resolve_found(self) -> None:
        repo = FakeRepo()
        event = create_event(TemporalEventType.FINDING, "src_a", EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT))
        repo.upsert_event(event)
        cid = canonical_event_id(event.event_type, event.source_ref, event.timestamp)
        canonical = CanonicalTimelineEvent(
            canonical_event_id=cid,
            event_id=event.event_id,
            source_ref=event.source_ref,
            event_type=event.event_type,
            timestamp=event.timestamp,
        )
        repo.upsert_canonical_event(canonical)
        result = resolve_canonical_event(repo, event.event_id)
        assert result.canonical_event_id == cid

    def test_resolve_not_found(self) -> None:
        repo = FakeRepo()
        event = create_event(TemporalEventType.FINDING, "src_a", EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT))
        repo.upsert_event(event)
        with pytest.raises(TimelineNotFoundError):
            resolve_canonical_event(repo, event.event_id)


class TestProtocols:
    def test_repo_protocol(self) -> None:
        repo = FakeRepo()
        assert isinstance(repo, TimelineRepository)

    def test_ordering_protocol(self) -> None:
        class TestStrategy:
            def order_events(self, events: list[TimelineEvent]) -> tuple[str, ...]:
                result = order_events(events, direction=OrderDirection.ASCENDING)
                return result.ordered_ids

        strategy = TestStrategy()
        assert isinstance(strategy, TimelineOrderingStrategy)

    def test_validator_protocol(self) -> None:
        class TestValidator:
            def validate_timestamp(self, ts: EventTimestamp) -> bool:
                return ts.epoch_millis is not None

            def validate_interval(self, start: EventTimestamp, end: EventTimestamp) -> bool:
                s = start.epoch_millis or 0
                e = end.epoch_millis or 0
                return s <= e

            def validate_event(self, event: TimelineEvent) -> bool:
                return True

        validator = TestValidator()
        assert isinstance(validator, TimelineValidator)


class TestUpsertCanonicalEvent:
    def test_upsert_rejects_invalid_canonical_before_storage(self) -> None:
        repo = FakeRepo()
        event = create_event(
            TemporalEventType.FINDING,
            "src_a",
            EventTimestamp(epoch_millis=1000, resolution=TemporalResolution.EXACT),
        )
        canonical = CanonicalTimelineEvent(
            canonical_event_id="canonical_event_wrong",
            event_id=event.event_id,
            source_ref=event.source_ref,
            event_type=event.event_type,
            timestamp=event.timestamp,
        )

        with pytest.raises(TimelineValidationError, match="does not match"):
            upsert_canonical_event(repo, canonical)

        assert repo._canonicals == {}
