from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

import peep
from peep.events import COMMAND_OBSERVED, PeepEvent
from peep.store import EventStore
from peep.subscription import EventSubscription


def _make_event(**overrides: object) -> PeepEvent:
    base: dict[str, object] = {
        "event_id": "evt-1",
        "event_type": COMMAND_OBSERVED,
        "occurred_at": datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        "source_type": "powershell",
        "source_id": "host-1",
        "session_id": "session-1",
        "sequence": 0,
    }
    base.update(overrides)
    return PeepEvent(**base)  # type: ignore[arg-type]


def _make_store(tmp_path: Path) -> EventStore:
    return EventStore(tmp_path / "events.db")


def _populate(store: EventStore) -> None:
    store.append_event(
        _make_event(event_id="a0", session_id="session-a", sequence=0)
    )
    store.append_event(
        _make_event(event_id="b0", session_id="session-b", sequence=0)
    )
    store.append_event(
        _make_event(event_id="a1", session_id="session-a", sequence=1)
    )
    store.append_event(
        _make_event(event_id="b1", session_id="session-b", sequence=1)
    )


def test_default_initial_position_zero(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        sub = EventSubscription(store)
        assert sub.position == 0
    finally:
        store.close()


def test_explicit_zero_initial_position_accepted(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        sub = EventSubscription(store, initial_position=0)
        assert sub.position == 0
    finally:
        store.close()


def test_initial_position_equal_count_accepted(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store, initial_position=4)
        assert sub.position == 4
    finally:
        store.close()


def test_negative_initial_position_raises(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        try:
            EventSubscription(store, initial_position=-1)
        except ValueError as exc:
            assert str(exc) == "initial_position must be greater than or equal to 0"
        else:
            raise AssertionError("expected ValueError")
    finally:
        store.close()


def test_initial_position_above_count_raises(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        try:
            EventSubscription(store, initial_position=5)
        except ValueError as exc:
            assert str(exc) == "initial_position exceeds stored event count"
        else:
            raise AssertionError("expected ValueError")
    finally:
        store.close()


def test_constructor_does_not_consume_events(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store)
        assert sub.position == 0
    finally:
        store.close()


def test_constructor_does_not_alter_event_count(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        before = len(store.read_all())
        EventSubscription(store)
        assert len(store.read_all()) == before
    finally:
        store.close()


def test_position_property_returns_current(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store, initial_position=2)
        assert sub.position == 2
    finally:
        store.close()


def test_position_property_cannot_be_assigned(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        sub = EventSubscription(store)
        try:
            sub.position = 2  # type: ignore[misc]
        except AttributeError:
            pass
        else:
            raise AssertionError("expected AttributeError")
    finally:
        store.close()


def test_empty_store_poll_returns_empty(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        sub = EventSubscription(store)
        assert sub.poll() == []
    finally:
        store.close()


def test_empty_poll_leaves_position_unchanged(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        sub = EventSubscription(store)
        sub.poll()
        assert sub.position == 0
    finally:
        store.close()


def test_repeated_empty_polls_empty(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        sub = EventSubscription(store)
        assert sub.poll() == []
        assert sub.poll() == []
    finally:
        store.close()


def test_subscription_at_current_end_returns_empty(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store, initial_position=4)
        assert sub.poll() == []
    finally:
        store.close()


def test_subscription_at_zero_returns_every_event(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store)
        assert len(sub.poll()) == 4
    finally:
        store.close()


def test_returned_events_preserve_global_append_order(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store)
        ids = [e.event_id for e in sub.poll()]
        assert ids == ["a0", "b0", "a1", "b1"]
    finally:
        store.close()


def test_returned_events_multiple_sessions(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store)
        events = sub.poll()
        assert {e.session_id for e in events} == {"session-a", "session-b"}
    finally:
        store.close()


def test_duplicate_session_sequences_preserved(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store)
        sequences = [e.sequence for e in sub.poll()]
        assert sequences == [0, 0, 1, 1]
    finally:
        store.close()


def test_poll_advances_position(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store)
        events = sub.poll()
        assert sub.position == len(events)
    finally:
        store.close()


def test_second_poll_no_repeat(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store)
        sub.poll()
        assert sub.poll() == []
    finally:
        store.close()


def test_appended_events_appear_in_second_poll(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store)
        sub.poll()
        store.append_event(
            _make_event(event_id="c0", session_id="session-c", sequence=0)
        )
        events = sub.poll()
        assert [e.event_id for e in events] == ["c0"]
    finally:
        store.close()


def test_position_advances_monotonically(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store)
        first = sub.poll()
        store.append_event(
            _make_event(event_id="c0", session_id="session-c", sequence=0)
        )
        second = sub.poll()
        assert sub.position == len(first) + len(second)
    finally:
        store.close()


def test_event_fields_unchanged(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        store.append_event(
            _make_event(
                event_id="e1",
                event_type="custom.type",
                source_type="src",
                source_id="host-1",
                session_id="sess-1",
                sequence=7,
            )
        )
        sub = EventSubscription(store)
        event = sub.poll()[0]
        assert event.event_id == "e1"
        assert event.event_type == "custom.type"
        assert event.source_type == "src"
        assert event.source_id == "host-1"
        assert event.session_id == "sess-1"
        assert event.sequence == 7
        assert event.schema_version == 1
    finally:
        store.close()


def test_payload_unchanged(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        payload = {"text": "hello\n"}
        store.append_event(_make_event(event_id="e1", payload=payload))
        sub = EventSubscription(store)
        assert sub.poll()[0].payload == payload
    finally:
        store.close()


def test_metadata_unchanged(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        metadata = {"host": "h"}
        store.append_event(_make_event(event_id="e1", metadata=metadata))
        sub = EventSubscription(store)
        assert sub.poll()[0].metadata == metadata
    finally:
        store.close()


def test_resumed_subscription_begins_at_position(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store, initial_position=2)
        assert sub.position == 2
    finally:
        store.close()


def test_resumed_subscription_excludes_consumed(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store, initial_position=2)
        ids = [e.event_id for e in sub.poll()]
        assert ids == ["a1", "b1"]
    finally:
        store.close()


def test_resumed_subscription_returns_later_events(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store, initial_position=4)
        store.append_event(
            _make_event(event_id="c0", session_id="session-c", sequence=0)
        )
        assert [e.event_id for e in sub.poll()] == ["c0"]
    finally:
        store.close()


def test_resume_at_current_end_returns_empty(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store, initial_position=4)
        assert sub.poll() == []
    finally:
        store.close()


def test_saved_position_accepted_by_another(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        first = EventSubscription(store)
        first.poll()
        saved = first.position
        second = EventSubscription(store, initial_position=saved)
        assert second.poll() == []
    finally:
        store.close()


def test_separate_subscriptions_begin_independently(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub_a = EventSubscription(store)
        sub_b = EventSubscription(store)
        assert sub_a.position == 0
        assert sub_b.position == 0
    finally:
        store.close()


def test_polling_one_does_not_advance_another(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub_a = EventSubscription(store)
        sub_b = EventSubscription(store)
        sub_a.poll()
        assert sub_b.position == 0
    finally:
        store.close()


def test_separate_subscriptions_may_consume_same_events(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub_a = EventSubscription(store)
        sub_b = EventSubscription(store)
        assert len(sub_a.poll()) == 4
        assert len(sub_b.poll()) == 4
    finally:
        store.close()


def test_different_starting_positions_different_slices(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub_a = EventSubscription(store, initial_position=1)
        sub_b = EventSubscription(store, initial_position=3)
        assert [e.event_id for e in sub_a.poll()] == ["b0", "a1", "b1"]
        assert [e.event_id for e in sub_b.poll()] == ["b1"]
    finally:
        store.close()


def test_later_appends_visible_independently(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub_a = EventSubscription(store)
        sub_b = EventSubscription(store)
        sub_a.poll()
        store.append_event(
            _make_event(event_id="c0", session_id="session-c", sequence=0)
        )
        assert [e.event_id for e in sub_a.poll()] == ["c0"]
        assert [e.event_id for e in sub_b.poll()] == ["a0", "b0", "a1", "b1", "c0"]
    finally:
        store.close()


def test_constructor_does_not_call_read_all(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        calls: list[int] = []
        monkeypatch.setattr(
            store, "read_all", lambda: calls.append(1) or []  # type: ignore[func-returns-value]
        )
        EventSubscription(store)
        assert calls == []
    finally:
        store.close()


def test_constructor_uses_count_only(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        counts: list[int] = []
        reads: list[int] = []
        monkeypatch.setattr(
            store, "event_count", lambda: counts.append(1) or 4  # type: ignore[func-returns-value]
        )
        monkeypatch.setattr(
            store, "read_all", lambda: reads.append(1) or []  # type: ignore[func-returns-value]
        )
        sub = EventSubscription(store, initial_position=2)
        assert sub.position == 2
        assert counts == [1]
        assert reads == []
    finally:
        store.close()


def test_poll_does_not_call_read_all(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store)
        calls: list[int] = []
        monkeypatch.setattr(
            store, "read_all", lambda: calls.append(1) or []  # type: ignore[func-returns-value]
        )
        sub.poll()
        sub.poll()
        assert calls == []
    finally:
        store.close()


def test_poll_requests_exact_current_position(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store, initial_position=2)
        requested: list[int] = []
        original = store.read_from_position

        def spy(position: int) -> list[PeepEvent]:
            requested.append(position)
            return original(position)

        monkeypatch.setattr(store, "read_from_position", spy)
        ids = [e.event_id for e in sub.poll()]
        assert ids == ["a1", "b1"]
        assert requested == [2]
    finally:
        store.close()


def test_poll_retrieves_only_incremental_suffix(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = _make_store(tmp_path)
    try:
        for i in range(1000):
            store.append_event(
                _make_event(
                    event_id=f"bulk-{i}",
                    session_id="session-s",
                    sequence=i,
                )
            )
        sub = EventSubscription(store)
        sub.poll()
        saved = sub.position
        requested: list[int] = []
        original = store.read_from_position

        def spy(position: int) -> list[PeepEvent]:
            requested.append(position)
            return original(position)

        monkeypatch.setattr(store, "read_from_position", spy)
        store.append_event(
            _make_event(
                event_id="new-1",
                session_id="session-s",
                sequence=1000,
            )
        )
        events = sub.poll()
        assert [e.event_id for e in events] == ["new-1"]
        assert saved == 1000
        assert requested == [1000]
    finally:
        store.close()


class _FailingStore:
    def __init__(self) -> None:
        self.calls = 0

    def event_count(self) -> int:
        self.calls += 1
        raise OSError("read failed")


def test_store_read_failure_preserves_position(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store)
        sub.poll()
        saved = sub.position
        failing = _FailingStore()
        monkeypatch.setattr(sub, "_store", failing)
        try:
            sub.poll()
        except OSError:
            pass
        else:
            raise AssertionError("expected OSError")
        assert sub.position == saved
    finally:
        store.close()


def test_unexpected_count_regression_raises(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store, initial_position=2)
        sub._position = 6  # noqa: SLF001 - controlled regression
        try:
            sub.poll()
        except RuntimeError as exc:
            assert str(exc) == "subscription position exceeds stored event count"
        else:
            raise AssertionError("expected RuntimeError")
    finally:
        store.close()


def test_count_regression_preserves_position(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store, initial_position=2)
        sub._position = 6  # noqa: SLF001 - controlled regression
        try:
            sub.poll()
        except RuntimeError:
            pass
        assert sub.position == 6
    finally:
        store.close()


def test_subscription_never_writes_to_store(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        before = len(store.read_all())
        sub = EventSubscription(store)
        sub.poll()
        assert len(store.read_all()) == before
    finally:
        store.close()


def test_subscription_never_changes_replay_order(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        _populate(store)
        before = [e.event_id for e in store.read_all()]
        sub = EventSubscription(store)
        sub.poll()
        after = [e.event_id for e in store.read_all()]
        assert after == before
    finally:
        store.close()


def test_package_export_references_canonical_subscription(
    tmp_path: Path,
) -> None:
    assert peep.EventSubscription is EventSubscription
