from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest

from peep.events import COMMAND_OBSERVED, SESSION_STARTED, PeepEvent
from peep.store import EventStore


def _make_event(
    tmp_path: Path,
    **overrides: object,
) -> PeepEvent:
    base: dict[str, object] = {
        "event_id": "evt-1",
        "event_type": COMMAND_OBSERVED,
        "occurred_at": datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        "source_type": "test.source",
        "source_id": "source-1",
        "session_id": "session-1",
        "sequence": 0,
    }
    base.update(overrides)
    return PeepEvent(**base)  # type: ignore[arg-type]


def _store(tmp_path: Path) -> EventStore:
    return EventStore(tmp_path / "events.db")


def test_database_created_automatically(tmp_path: Path) -> None:
    path = tmp_path / "subdir" / "events.db"
    EventStore(path)
    assert path.exists()


def test_schema_created_automatically(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        with sqlite3.connect(store._database_path) as conn:  # noqa: SLF001
            row = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='events'"
            ).fetchone()
            assert row is not None
            columns = {
                r[1]
                for r in conn.execute("PRAGMA table_info(events)").fetchall()
            }
            assert {
                "event_id",
                "sequence",
                "event_type",
                "occurred_at",
                "source_type",
                "source_id",
                "session_id",
                "payload_json",
                "metadata_json",
                "schema_version",
            } <= columns
    finally:
        store.close()


def test_append_valid_event(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        event = _make_event(tmp_path)
        store.append_event(event)
        assert store.get_event("evt-1") is not None
    finally:
        store.close()


def test_retrieve_existing_event(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        event = _make_event(tmp_path, event_id="evt-42")
        store.append_event(event)
        fetched = store.get_event("evt-42")
        assert fetched == event
    finally:
        store.close()


def test_missing_event_returns_none(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        assert store.get_event("missing") is None
    finally:
        store.close()


def test_duplicate_event_raises_integrity_error(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        store.append_event(_make_event(tmp_path, event_id="dup"))
        with pytest.raises(sqlite3.IntegrityError):
            store.append_event(_make_event(tmp_path, event_id="dup"))
    finally:
        store.close()


def test_read_session_returns_ordered_events(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        for seq in (3, 1, 2):
            store.append_event(
                _make_event(
                    tmp_path,
                    event_id=f"evt-{seq}",
                    sequence=seq,
                )
            )
        events = store.read_session("session-1")
        assert [e.sequence for e in events] == [1, 2, 3]
    finally:
        store.close()


def test_read_since_returns_only_newer_events(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        for seq in range(5):
            store.append_event(
                _make_event(
                    tmp_path,
                    event_id=f"evt-{seq}",
                    sequence=seq,
                )
            )
        events = store.read_since("session-1", 2)
        assert [e.sequence for e in events] == [3, 4]
    finally:
        store.close()


def test_payload_round_trips(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        payload = {"command": "ls", "args": ["-l", "/tmp"]}
        store.append_event(_make_event(tmp_path, payload=payload))
        fetched = store.get_event("evt-1")
        assert fetched is not None
        assert fetched.payload == payload
    finally:
        store.close()


def test_metadata_round_trips(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        metadata = {"host": "archetron", "user": "ops"}
        store.append_event(_make_event(tmp_path, metadata=metadata))
        fetched = store.get_event("evt-1")
        assert fetched is not None
        assert fetched.metadata == metadata
    finally:
        store.close()


def test_schema_version_preserved(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        store.append_event(_make_event(tmp_path, schema_version=1))
        fetched = store.get_event("evt-1")
        assert fetched is not None
        assert fetched.schema_version == 1
    finally:
        store.close()


def test_empty_database_returns_empty_list(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        assert store.read_session("session-1") == []
        assert store.read_since("session-1", 0) == []
    finally:
        store.close()


def test_append_rejects_invalid_event(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        with pytest.raises(ValueError):
            store.append_event(_make_event(tmp_path, event_id=""))
    finally:
        store.close()


def test_existing_data_preserved(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        store.append_event(_make_event(tmp_path, event_id="kept"))
    finally:
        store.close()

    reopened = EventStore(tmp_path / "events.db")
    try:
        assert reopened.get_event("kept") is not None
    finally:
        reopened.close()


def test_read_all_empty_database(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        assert store.read_all() == []
    finally:
        store.close()


def test_read_all_one_event(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        event = _make_event(tmp_path, event_id="e1", sequence=5)
        store.append_event(event)
        assert store.read_all() == [event]
    finally:
        store.close()


def test_read_all_multiple_sessions(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        events = [
            _make_event(tmp_path, event_id="a0", session_id="session-a", sequence=0),
            _make_event(tmp_path, event_id="b0", session_id="session-b", sequence=0),
            _make_event(tmp_path, event_id="a1", session_id="session-a", sequence=1),
            _make_event(tmp_path, event_id="b1", session_id="session-b", sequence=1),
        ]
        for event in events:
            store.append_event(event)
        assert store.read_all() == events
    finally:
        store.close()


def test_read_all_preserves_global_append_order(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        events = [
            _make_event(tmp_path, event_id="a0", session_id="session-a", sequence=0),
            _make_event(tmp_path, event_id="b0", session_id="session-b", sequence=0),
            _make_event(tmp_path, event_id="a1", session_id="session-a", sequence=1),
            _make_event(tmp_path, event_id="b1", session_id="session-b", sequence=1),
        ]
        for event in events:
            store.append_event(event)
        result = store.read_all()
        assert [e.event_id for e in result] == ["a0", "b0", "a1", "b1"]
    finally:
        store.close()


def test_read_all_does_not_order_by_session_sequence(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        store.append_event(
            _make_event(tmp_path, event_id="b5", session_id="session-b", sequence=5)
        )
        store.append_event(
            _make_event(tmp_path, event_id="a0", session_id="session-a", sequence=0)
        )
        result = store.read_all()
        assert [e.event_id for e in result] == ["b5", "a0"]
    finally:
        store.close()


def test_read_all_preserves_event_values(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        event = _make_event(
            tmp_path,
            event_id="e1",
            event_type="custom.type",
            source_type="src-type",
            source_id="src-1",
            session_id="sess-1",
            sequence=3,
        )
        store.append_event(event)
        result = store.read_all()[0]
        assert result.event_id == event.event_id
        assert result.event_type == event.event_type
        assert result.occurred_at == event.occurred_at
        assert result.source_type == event.source_type
        assert result.source_id == event.source_id
        assert result.session_id == event.session_id
        assert result.sequence == event.sequence
        assert result.schema_version == event.schema_version
    finally:
        store.close()


def test_read_all_preserves_payload(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        payload = {"text": "hello\n", "n": 1}
        store.append_event(_make_event(tmp_path, event_id="e1", payload=payload))
        assert store.read_all()[0].payload == payload
    finally:
        store.close()


def test_read_all_preserves_metadata(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        metadata = {"host": "h", "k": "v"}
        store.append_event(_make_event(tmp_path, event_id="e1", metadata=metadata))
        assert store.read_all()[0].metadata == metadata
    finally:
        store.close()


def test_read_all_returns_reconstructed_events(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        event = _make_event(tmp_path, event_id="e1", payload={"a": 1})
        store.append_event(event)
        result = store.read_all()[0]
        assert isinstance(result, PeepEvent)
        assert result is not event
        assert result == event
    finally:
        store.close()


def test_read_all_repeated_calls_equivalent(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        events = [
            _make_event(tmp_path, event_id="e1"),
            _make_event(tmp_path, event_id="e2"),
        ]
        for event in events:
            store.append_event(event)
        first = store.read_all()
        second = store.read_all()
        assert first == second
        assert [e.event_id for e in first] == [e.event_id for e in second]
    finally:
        store.close()


def test_read_all_does_not_modify_stored_events(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        payload = {"text": "hello"}
        store.append_event(_make_event(tmp_path, event_id="e1", payload=payload))
        store.read_all()
        assert store.read_all()[0].payload == payload
    finally:
        store.close()


def _populate(store: EventStore, tmp_path: Path) -> None:
    store.append_event(
        _make_event(tmp_path, event_id="a0", session_id="session-a", sequence=0)
    )
    store.append_event(
        _make_event(tmp_path, event_id="b0", session_id="session-b", sequence=0)
    )
    store.append_event(
        _make_event(tmp_path, event_id="a1", session_id="session-a", sequence=1)
    )
    store.append_event(
        _make_event(tmp_path, event_id="b1", session_id="session-b", sequence=1)
    )


def test_empty_store_count_is_zero(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        assert store.event_count() == 0
    finally:
        store.close()


def test_count_increments_after_append(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        assert store.event_count() == 0
        store.append_event(_make_event(tmp_path, event_id="e1"))
        assert store.event_count() == 1
        store.append_event(_make_event(tmp_path, event_id="e2"))
        assert store.event_count() == 2
    finally:
        store.close()


def test_count_does_not_materialize_events(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = _store(tmp_path)
    try:
        _populate(store, tmp_path)
        calls: list[str] = []
        monkeypatch.setattr(
            store,
            "read_all",
            lambda: calls.append("read_all") or [],  # type: ignore[func-returns-value]
        )
        assert store.event_count() == 4
        assert calls == []
    finally:
        store.close()


def test_read_position_zero_returns_all_events(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _populate(store, tmp_path)
        ids = [e.event_id for e in store.read_from_position(0)]
        assert ids == ["a0", "b0", "a1", "b1"]
    finally:
        store.close()


def test_read_position_one_skips_first_append(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _populate(store, tmp_path)
        ids = [e.event_id for e in store.read_from_position(1)]
        assert ids == ["b0", "a1", "b1"]
    finally:
        store.close()


def test_read_middle_position_returns_remaining(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _populate(store, tmp_path)
        ids = [e.event_id for e in store.read_from_position(2)]
        assert ids == ["a1", "b1"]
    finally:
        store.close()


def test_read_position_equal_count_returns_empty(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _populate(store, tmp_path)
        assert store.read_from_position(4) == []
    finally:
        store.close()


def test_read_negative_position_raises_exact_error(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _populate(store, tmp_path)
        with pytest.raises(ValueError) as exc:
            store.read_from_position(-1)
        assert str(exc.value) == "position must be greater than or equal to 0"
    finally:
        store.close()


def test_read_position_above_count_raises_exact_error(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _populate(store, tmp_path)
        with pytest.raises(ValueError) as exc:
            store.read_from_position(5)
        assert str(exc.value) == "position exceeds stored event count"
    finally:
        store.close()


def test_read_from_position_preserves_global_append_order(
    tmp_path: Path,
) -> None:
    store = _store(tmp_path)
    try:
        store.append_event(
            _make_event(
                tmp_path, event_id="b5", session_id="session-b", sequence=5
            )
        )
        store.append_event(
            _make_event(
                tmp_path, event_id="a0", session_id="session-a", sequence=0
            )
        )
        ids = [e.event_id for e in store.read_from_position(0)]
        assert ids == ["b5", "a0"]
    finally:
        store.close()


def test_read_from_position_multiple_sessions(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _populate(store, tmp_path)
        sessions = {e.session_id for e in store.read_from_position(0)}
        assert sessions == {"session-a", "session-b"}
    finally:
        store.close()


def test_read_from_position_duplicate_session_sequences(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _populate(store, tmp_path)
        sequences = [e.sequence for e in store.read_from_position(0)]
        assert sequences == [0, 0, 1, 1]
    finally:
        store.close()


def test_read_from_position_preserves_event_fields(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        event = _make_event(
            tmp_path,
            event_id="e1",
            event_type="custom.type",
            source_type="src-type",
            source_id="src-1",
            session_id="sess-1",
            sequence=3,
            schema_version=1,
        )
        store.append_event(event)
        result = store.read_from_position(0)[0]
        assert result.event_id == event.event_id
        assert result.event_type == event.event_type
        assert result.occurred_at == event.occurred_at
        assert result.source_type == event.source_type
        assert result.source_id == event.source_id
        assert result.session_id == event.session_id
        assert result.sequence == event.sequence
        assert result.schema_version == event.schema_version
    finally:
        store.close()


def test_read_from_position_preserves_payload(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        payload = {"text": "hello\n", "n": 1}
        store.append_event(_make_event(tmp_path, event_id="e1", payload=payload))
        assert store.read_from_position(0)[0].payload == payload
    finally:
        store.close()


def test_read_from_position_preserves_metadata(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        metadata = {"host": "h", "k": "v"}
        store.append_event(
            _make_event(tmp_path, event_id="e1", metadata=metadata)
        )
        assert store.read_from_position(0)[0].metadata == metadata
    finally:
        store.close()


def test_read_from_position_does_not_call_read_all(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = _store(tmp_path)
    try:
        _populate(store, tmp_path)
        calls: list[str] = []
        monkeypatch.setattr(
            store,
            "read_all",
            lambda: calls.append("read_all") or [],  # type: ignore[func-returns-value]
        )
        result = store.read_from_position(2)
        assert [e.event_id for e in result] == ["a1", "b1"]
        assert calls == []
    finally:
        store.close()


def test_read_from_position_matches_read_all_slice(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _populate(store, tmp_path)
        all_events = store.read_all()
        for position in range(len(all_events) + 1):
            sliced = [e.event_id for e in all_events[position:]]
            incremental = [
                e.event_id for e in store.read_from_position(position)
            ]
            assert incremental == sliced
    finally:
        store.close()


def _query_populate(store: EventStore, tmp_path: Path) -> None:
    store.append_event(
        _make_event(
            tmp_path,
            event_id="a0",
            session_id="session-a",
            source_id="host-a",
            sequence=0,
        )
    )
    store.append_event(
        _make_event(
            tmp_path,
            event_id="b0",
            event_type=SESSION_STARTED,
            session_id="session-b",
            source_id="host-b",
            sequence=0,
        )
    )
    store.append_event(
        _make_event(
            tmp_path,
            event_id="a1",
            session_id="session-a",
            source_id="host-a",
            sequence=1,
        )
    )
    store.append_event(
        _make_event(
            tmp_path,
            event_id="b1",
            event_type=SESSION_STARTED,
            session_id="session-b",
            source_id="host-b",
            sequence=1,
        )
    )


def test_query_unfiltered_returns_all_events(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _query_populate(store, tmp_path)
        ids = [e.event_id for e in store.query_events()]
        assert ids == ["a0", "b0", "a1", "b1"]
    finally:
        store.close()


def test_query_session_filter(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _query_populate(store, tmp_path)
        result = store.query_events(session_id="session-a")
        assert [e.event_id for e in result] == ["a0", "a1"]
    finally:
        store.close()


def test_query_source_filter(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _query_populate(store, tmp_path)
        result = store.query_events(source_id="host-b")
        assert [e.event_id for e in result] == ["b0", "b1"]
    finally:
        store.close()


def test_query_event_type_filter(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _query_populate(store, tmp_path)
        result = store.query_events(event_type=SESSION_STARTED)
        assert [e.event_id for e in result] == ["b0", "b1"]
    finally:
        store.close()


def test_query_sequence_lower_bound_inclusive(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _query_populate(store, tmp_path)
        result = store.query_events(first_sequence=1)
        assert [e.event_id for e in result] == ["a1", "b1"]
    finally:
        store.close()


def test_query_sequence_upper_bound_inclusive(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _query_populate(store, tmp_path)
        result = store.query_events(last_sequence=0)
        assert [e.event_id for e in result] == ["a0", "b0"]
    finally:
        store.close()


def test_query_sequence_exact_boundary(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _query_populate(store, tmp_path)
        result = store.query_events(
            first_sequence=0, last_sequence=0
        )
        assert [e.event_id for e in result] == ["a0", "b0"]
    finally:
        store.close()


def test_query_combined_filters_use_and(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _query_populate(store, tmp_path)
        result = store.query_events(
            session_id="session-a",
            event_type=COMMAND_OBSERVED,
        )
        assert [e.event_id for e in result] == ["a0", "a1"]
        narrowed = store.query_events(
            session_id="session-a",
            first_sequence=1,
        )
        assert [e.event_id for e in narrowed] == ["a1"]
    finally:
        store.close()


def test_query_no_matches_returns_empty(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _query_populate(store, tmp_path)
        assert store.query_events(session_id="missing") == []
        assert store.query_events(event_type="missing.type") == []
        assert store.query_events(first_sequence=10) == []
    finally:
        store.close()


def test_query_preserves_global_append_order(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _query_populate(store, tmp_path)
        ids = [e.event_id for e in store.query_events()]
        assert ids == ["a0", "b0", "a1", "b1"]
        filtered = [e.event_id for e in store.query_events(first_sequence=0)]
        assert filtered == ["a0", "b0", "a1", "b1"]
    finally:
        store.close()


def test_query_interleaved_sessions_append_order(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _query_populate(store, tmp_path)
        result = store.query_events(first_sequence=0, last_sequence=1)
        assert [e.event_id for e in result] == ["a0", "b0", "a1", "b1"]
    finally:
        store.close()


def test_query_duplicate_session_sequences_valid(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _query_populate(store, tmp_path)
        sequences = [e.sequence for e in store.query_events()]
        assert sequences == [0, 0, 1, 1]
    finally:
        store.close()


def test_query_preserves_payload(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        payload = {"text": "hello\n", "n": 1}
        store.append_event(
            _make_event(tmp_path, event_id="e1", payload=payload)
        )
        assert store.query_events()[0].payload == payload
    finally:
        store.close()


def test_query_preserves_metadata(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        metadata = {"host": "h", "k": "v"}
        store.append_event(
            _make_event(tmp_path, event_id="e1", metadata=metadata)
        )
        assert store.query_events()[0].metadata == metadata
    finally:
        store.close()


def test_query_preserves_schema_version(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        store.append_event(
            _make_event(tmp_path, event_id="e1", schema_version=1)
        )
        result = store.query_events()[0]
        assert result.schema_version == 1
        assert result.schema_version == store.read_all()[0].schema_version
    finally:
        store.close()


def test_query_uses_parameterized_values(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = _store(tmp_path)
    try:
        _query_populate(store, tmp_path)
        real_connection = store._connection  # noqa: SLF001
        recorded: list[tuple[str, object]] = []

        class _RecordingConnection:
            def execute(self, sql: str, params: object = ()) -> object:
                recorded.append((sql, params))
                return real_connection.execute(sql, params)

            def close(self) -> None:
                real_connection.close()

        monkeypatch.setattr(store, "_connection", _RecordingConnection())
        store.query_events(
            session_id="session-a",
            source_id="host-a",
            event_type=COMMAND_OBSERVED,
            first_sequence=1,
            last_sequence=1,
        )
        sql, params = recorded[0]
        assert "session-a" not in sql
        assert "host-a" not in sql
        assert COMMAND_OBSERVED not in sql
        assert params == [
            "session-a",
            "host-a",
            COMMAND_OBSERVED,
            1,
            1,
        ]
    finally:
        store.close()


def test_query_does_not_call_read_all(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = _store(tmp_path)
    try:
        _query_populate(store, tmp_path)
        calls: list[str] = []
        monkeypatch.setattr(
            store,
            "read_all",
            lambda: calls.append("read_all") or [],  # type: ignore[func-returns-value]
        )
        store.query_events()
        store.query_events(session_id="session-a")
        assert calls == []
    finally:
        store.close()


def test_query_matches_filtered_read_all_slice(tmp_path: Path) -> None:
    store = _store(tmp_path)
    try:
        _query_populate(store, tmp_path)
        all_events = store.read_all()
        filtered = [
            e
            for e in all_events
            if e.session_id == "session-b"
            and e.event_type == SESSION_STARTED
            and e.sequence >= 0
            and e.sequence <= 1
        ]
        queried = store.query_events(
            session_id="session-b",
            event_type=SESSION_STARTED,
            first_sequence=0,
            last_sequence=1,
        )
        assert [e.event_id for e in queried] == [
            e.event_id for e in filtered
        ]
        assert [e.event_id for e in queried] == ["b0", "b1"]
    finally:
        store.close()
