from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

import peep
from peep.events import COMMAND_OBSERVED, SESSION_STARTED, PeepEvent
from peep.replay import EventReplay
from peep.store import EventStore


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


def _make_replay(tmp_path: Path) -> tuple[EventReplay, EventStore]:
    store = EventStore(tmp_path / "events.db")
    return EventReplay(store), store


def _populate(store: EventStore) -> None:
    store.append_event(
        _make_event(
            event_id="a0",
            session_id="session-a",
            source_id="host-a",
            sequence=0,
        )
    )
    store.append_event(
        _make_event(
            event_id="b0",
            event_type=SESSION_STARTED,
            session_id="session-b",
            source_id="host-b",
            sequence=0,
        )
    )
    store.append_event(
        _make_event(
            event_id="a1",
            session_id="session-a",
            source_id="host-a",
            sequence=1,
        )
    )
    store.append_event(
        _make_event(
            event_id="b1",
            event_type=SESSION_STARTED,
            session_id="session-b",
            source_id="host-b",
            sequence=1,
        )
    )


def test_replay_accepts_event_store(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        assert replay is not None
    finally:
        store.close()


def test_events_empty_store(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        assert list(replay.events()) == []
    finally:
        store.close()


def test_session_empty_when_no_match(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        assert list(replay.session("missing")) == []
    finally:
        store.close()


def test_source_empty_when_no_match(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        assert list(replay.source("missing")) == []
    finally:
        store.close()


def test_event_type_empty_when_no_match(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        assert list(replay.event_type("missing.type")) == []
    finally:
        store.close()


def test_between_empty_when_no_match(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        assert list(replay.between(10, 20)) == []
    finally:
        store.close()


def test_between_inverted_range_empty(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        assert list(replay.between(5, 1)) == []
    finally:
        store.close()


def test_events_returns_every_event(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        assert len(list(replay.events())) == 4
    finally:
        store.close()


def test_events_preserves_append_order_across_sessions(
    tmp_path: Path,
) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        ids = [e.event_id for e in replay.events()]
        assert ids == ["a0", "b0", "a1", "b1"]
    finally:
        store.close()


def test_events_preserves_duplicate_sequences(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        sequences = [e.sequence for e in replay.events()]
        assert sequences == [0, 0, 1, 1]
    finally:
        store.close()


def test_events_returns_peep_event_objects(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        assert all(isinstance(e, PeepEvent) for e in replay.events())
    finally:
        store.close()


def test_events_preserves_all_fields(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        event = next(e for e in replay.events() if e.event_id == "a0")
        assert event.event_type == COMMAND_OBSERVED
        assert event.source_type == "powershell"
        assert event.source_id == "host-a"
        assert event.session_id == "session-a"
        assert event.sequence == 0
        assert event.schema_version == 1
    finally:
        store.close()


def test_repeated_replay_equivalent(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        first = list(replay.events())
        second = list(replay.events())
        assert first == second
        assert [e.event_id for e in first] == [e.event_id for e in second]
    finally:
        store.close()


def test_session_filter_exact_match(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        result = list(replay.session("session-a"))
        assert [e.event_id for e in result] == ["a0", "a1"]
    finally:
        store.close()


def test_session_filter_case_sensitive(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        assert list(replay.session("SESSION-A")) == []
    finally:
        store.close()


def test_session_filter_preserves_insertion_order(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        result = list(replay.session("session-a"))
        assert [e.sequence for e in result] == [0, 1]
    finally:
        store.close()


def test_session_filter_excludes_other_sessions(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        result = list(replay.session("session-a"))
        assert all(e.session_id == "session-a" for e in result)
    finally:
        store.close()


def test_source_filter_exact_match(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        result = list(replay.source("host-a"))
        assert [e.event_id for e in result] == ["a0", "a1"]
    finally:
        store.close()


def test_source_filter_case_sensitive(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        assert list(replay.source("HOST-A")) == []
    finally:
        store.close()


def test_source_filter_preserves_insertion_order(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        result = list(replay.source("host-b"))
        assert [e.sequence for e in result] == [0, 1]
    finally:
        store.close()


def test_source_filter_ignores_source_type(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        store.append_event(
            _make_event(
                event_id="c0",
                source_type="git",
                source_id="host-a",
                session_id="session-c",
                sequence=0,
            )
        )
        result = list(replay.source("host-a"))
        assert len(result) == 3
        assert any(e.event_id == "c0" for e in result)
    finally:
        store.close()


def test_event_type_filter_exact_match(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        result = list(replay.event_type(SESSION_STARTED))
        assert [e.event_id for e in result] == ["b0", "b1"]
    finally:
        store.close()


def test_event_type_filter_case_sensitive(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        assert list(replay.event_type("SESSION_STARTED")) == []
    finally:
        store.close()


def test_event_type_filter_preserves_insertion_order(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        result = list(replay.event_type(COMMAND_OBSERVED))
        assert [e.sequence for e in result] == [0, 1]
    finally:
        store.close()


def test_between_lower_bound_inclusive(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        result = list(replay.between(1, 2))
        assert [e.sequence for e in result] == [1, 1]
    finally:
        store.close()


def test_between_upper_bound_inclusive(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        result = list(replay.between(0, 0))
        assert [e.sequence for e in result] == [0, 0]
    finally:
        store.close()


def test_between_excludes_below_lower(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        result = list(replay.between(1, 5))
        assert all(e.sequence >= 1 for e in result)
    finally:
        store.close()


def test_between_excludes_above_upper(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        result = list(replay.between(0, 0))
        assert all(e.sequence <= 0 for e in result)
    finally:
        store.close()


def test_between_multiple_sessions(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        result = list(replay.between(0, 0))
        assert len(result) == 2
        assert {e.session_id for e in result} == {"session-a", "session-b"}
    finally:
        store.close()


def test_between_preserves_insertion_order(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        result = list(replay.between(0, 1))
        assert [e.event_id for e in result] == ["a0", "b0", "a1", "b1"]
    finally:
        store.close()


def test_between_negative_bounds_accepted(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        result = list(replay.between(-2, 0))
        assert len(result) == 2
        assert [e.event_id for e in result] == ["a0", "b0"]
    finally:
        store.close()


def test_between_inverted_does_not_mutate(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        before = list(replay.events())
        list(replay.between(5, 1))
        assert list(replay.events()) == before
    finally:
        store.close()


def test_replay_does_not_change_event_count(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        before = len(list(replay.events()))
        list(replay.events())
        list(replay.session("session-a"))
        assert len(list(replay.events())) == before
    finally:
        store.close()


def test_replay_does_not_change_replay_order(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        before = [e.event_id for e in replay.events()]
        list(replay.session("session-a"))
        list(replay.between(0, 1))
        after = [e.event_id for e in replay.events()]
        assert after == before
    finally:
        store.close()


def test_replay_does_not_mutate_payload(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        payload = {"text": "hello\n", "k": "v"}
        store.append_event(
            _make_event(event_id="e1", session_id="s", payload=payload)
        )
        list(replay.events())
        assert store.read_all()[0].payload == payload
    finally:
        store.close()


def test_replay_does_not_mutate_metadata(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        metadata = {"host": "h", "k": "v"}
        store.append_event(
            _make_event(event_id="e1", session_id="s", metadata=metadata)
        )
        list(replay.events())
        assert store.read_all()[0].metadata == metadata
    finally:
        store.close()


def test_filtered_replay_does_not_mutate_payload_or_metadata(
    tmp_path: Path,
) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        payload = {"a": 1}
        metadata = {"b": 2}
        store.append_event(
            _make_event(
                event_id="e1",
                session_id="s",
                payload=payload,
                metadata=metadata,
            )
        )
        list(replay.session("s"))
        list(replay.source("host-1"))
        list(replay.event_type(COMMAND_OBSERVED))
        list(replay.between(0, 0))
        fetched = store.read_all()[0]
        assert fetched.payload == payload
        assert fetched.metadata == metadata
    finally:
        store.close()


def test_package_export_references_canonical_replay(tmp_path: Path) -> None:
    assert peep.EventReplay is EventReplay


def test_events_delegates_to_store_query(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        calls: list[dict[str, object]] = []
        original = store.query_events

        def spy(**kwargs: object) -> object:
            calls.append(kwargs)
            return original(**kwargs)

        monkeypatch.setattr(store, "query_events", spy)
        result = list(replay.events())
        assert len(result) == 4
        assert calls == [{}]
    finally:
        store.close()


def test_session_delegates_to_store_query(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        calls: list[dict[str, object]] = []
        original = store.query_events

        def spy(**kwargs: object) -> object:
            calls.append(kwargs)
            return original(**kwargs)

        monkeypatch.setattr(store, "query_events", spy)
        result = list(replay.session("session-a"))
        assert [e.event_id for e in result] == ["a0", "a1"]
        assert calls == [{"session_id": "session-a"}]
    finally:
        store.close()


def test_source_delegates_to_store_query(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        calls: list[dict[str, object]] = []
        original = store.query_events

        def spy(**kwargs: object) -> object:
            calls.append(kwargs)
            return original(**kwargs)

        monkeypatch.setattr(store, "query_events", spy)
        result = list(replay.source("host-b"))
        assert [e.event_id for e in result] == ["b0", "b1"]
        assert calls == [{"source_id": "host-b"}]
    finally:
        store.close()


def test_event_type_delegates_to_store_query(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        calls: list[dict[str, object]] = []
        original = store.query_events

        def spy(**kwargs: object) -> object:
            calls.append(kwargs)
            return original(**kwargs)

        monkeypatch.setattr(store, "query_events", spy)
        result = list(replay.event_type(SESSION_STARTED))
        assert [e.event_id for e in result] == ["b0", "b1"]
        assert calls == [{"event_type": SESSION_STARTED}]
    finally:
        store.close()


def test_between_delegates_to_store_query(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        calls: list[dict[str, object]] = []
        original = store.query_events

        def spy(**kwargs: object) -> object:
            calls.append(kwargs)
            return original(**kwargs)

        monkeypatch.setattr(store, "query_events", spy)
        result = list(replay.between(0, 1))
        assert [e.event_id for e in result] == ["a0", "b0", "a1", "b1"]
        assert calls == [{"first_sequence": 0, "last_sequence": 1}]
    finally:
        store.close()


def test_session_filter_does_not_call_read_all(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        calls: list[int] = []
        monkeypatch.setattr(
            store, "read_all", lambda: calls.append(1) or []  # type: ignore[func-returns-value]
        )
        list(replay.session("session-a"))
        assert calls == []
    finally:
        store.close()


def test_source_filter_does_not_call_read_all(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        calls: list[int] = []
        monkeypatch.setattr(
            store, "read_all", lambda: calls.append(1) or []  # type: ignore[func-returns-value]
        )
        list(replay.source("host-a"))
        assert calls == []
    finally:
        store.close()


def test_event_type_filter_does_not_call_read_all(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        calls: list[int] = []
        monkeypatch.setattr(
            store, "read_all", lambda: calls.append(1) or []  # type: ignore[func-returns-value]
        )
        list(replay.event_type(SESSION_STARTED))
        assert calls == []
    finally:
        store.close()


def test_between_filter_does_not_call_read_all(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        calls: list[int] = []
        monkeypatch.setattr(
            store, "read_all", lambda: calls.append(1) or []  # type: ignore[func-returns-value]
        )
        list(replay.between(0, 1))
        assert calls == []
    finally:
        store.close()


def test_replay_calls_remain_independent(tmp_path: Path) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        first = list(replay.session("session-a"))
        second = list(replay.session("session-a"))
        assert first == second
        assert [e.event_id for e in first] == ["a0", "a1"]
        assert [e.event_id for e in second] == ["a0", "a1"]
    finally:
        store.close()


def test_replay_does_not_change_subscription_positions(tmp_path: Path) -> None:
    from peep.subscription import EventSubscription

    replay, store = _make_replay(tmp_path)
    try:
        _populate(store)
        sub = EventSubscription(store)
        sub.poll()
        saved = sub.position
        list(replay.events())
        list(replay.session("session-a"))
        list(replay.source("host-a"))
        list(replay.event_type(SESSION_STARTED))
        list(replay.between(0, 1))
        assert sub.position == saved
    finally:
        store.close()


def test_replay_selective_filter_materializes_only_matching_rows(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    replay, store = _make_replay(tmp_path)
    try:
        for i in range(500):
            store.append_event(
                _make_event(
                    event_id=f"bulk-{i}",
                    session_id="session-a",
                    source_id="host-a",
                    sequence=i,
                )
            )
        store.append_event(
            _make_event(
                event_id="needle",
                session_id="session-b",
                source_id="host-b",
                sequence=0,
            )
        )
        requested: list[dict[str, object]] = []
        reads: list[int] = []
        original = store.query_events

        def spy(**kwargs: object) -> object:
            requested.append(kwargs)
            return original(**kwargs)

        monkeypatch.setattr(store, "query_events", spy)
        monkeypatch.setattr(
            store, "read_all", lambda: reads.append(1) or []  # type: ignore[func-returns-value]
        )
        result = list(replay.session("session-b"))
        assert [e.event_id for e in result] == ["needle"]
        assert requested == [{"session_id": "session-b"}]
        assert reads == []
    finally:
        store.close()
