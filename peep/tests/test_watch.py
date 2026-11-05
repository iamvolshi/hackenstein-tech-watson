from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

import peep
from peep.events import COMMAND_OBSERVED, PeepEvent
from peep.store import EventStore
from peep.subscription import EventSubscription
from peep.watch import EventWatch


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


def _make_watch(tmp_path: Path) -> tuple[EventWatch, EventStore]:
    store = _make_store(tmp_path)
    sub = EventSubscription(store)
    return EventWatch(sub), store


def test_empty_subscription_returns_zero(tmp_path: Path) -> None:
    watch, store = _make_watch(tmp_path)
    try:
        calls: list[PeepEvent] = []
        assert watch.run(calls.append) == 0
    finally:
        store.close()


def test_consumer_not_called_on_empty_poll(tmp_path: Path) -> None:
    watch, store = _make_watch(tmp_path)
    try:
        calls: list[PeepEvent] = []
        watch.run(calls.append)
        assert calls == []
    finally:
        store.close()


def test_single_event_dispatched(tmp_path: Path) -> None:
    watch, store = _make_watch(tmp_path)
    try:
        store.append_event(_make_event(event_id="e1"))
        calls: list[PeepEvent] = []
        watch.run(calls.append)
        assert [e.event_id for e in calls] == ["e1"]
    finally:
        store.close()


def test_multiple_events_dispatched_in_order(tmp_path: Path) -> None:
    watch, store = _make_watch(tmp_path)
    try:
        store.append_event(_make_event(event_id="e1"))
        store.append_event(_make_event(event_id="e2"))
        store.append_event(_make_event(event_id="e3"))
        calls: list[PeepEvent] = []
        watch.run(calls.append)
        assert [e.event_id for e in calls] == ["e1", "e2", "e3"]
    finally:
        store.close()


def test_returned_count_equals_dispatched(tmp_path: Path) -> None:
    watch, store = _make_watch(tmp_path)
    try:
        store.append_event(_make_event(event_id="e1"))
        store.append_event(_make_event(event_id="e2"))
        calls: list[PeepEvent] = []
        result = watch.run(calls.append)
        assert result == 2
        assert len(calls) == 2
    finally:
        store.close()


def test_consumer_exception_propagates(tmp_path: Path) -> None:
    watch, store = _make_watch(tmp_path)
    try:
        store.append_event(_make_event(event_id="e1"))

        def fail(_event: PeepEvent) -> None:
            raise RuntimeError("consumer failed")

        with pytest.raises(RuntimeError) as exc:
            watch.run(fail)
        assert str(exc.value) == "consumer failed"
    finally:
        store.close()


def test_consumer_exception_stops_later_dispatch(tmp_path: Path) -> None:
    watch, store = _make_watch(tmp_path)
    try:
        store.append_event(_make_event(event_id="e1"))
        store.append_event(_make_event(event_id="e2"))
        calls: list[str] = []

        def failing(event: PeepEvent) -> None:
            calls.append(event.event_id)
            if event.event_id == "e1":
                raise RuntimeError("consumer failed")

        with pytest.raises(RuntimeError):
            watch.run(failing)
        assert calls == ["e1"]
    finally:
        store.close()


def test_payload_unchanged(tmp_path: Path) -> None:
    watch, store = _make_watch(tmp_path)
    try:
        payload = {"text": "hello\n"}
        store.append_event(_make_event(event_id="e1", payload=payload))
        calls: list[PeepEvent] = []
        watch.run(calls.append)
        assert calls[0].payload == payload
    finally:
        store.close()


def test_metadata_unchanged(tmp_path: Path) -> None:
    watch, store = _make_watch(tmp_path)
    try:
        metadata = {"host": "h"}
        store.append_event(_make_event(event_id="e1", metadata=metadata))
        calls: list[PeepEvent] = []
        watch.run(calls.append)
        assert calls[0].metadata == metadata
    finally:
        store.close()


def test_package_export_references_canonical_watch() -> None:
    assert peep.EventWatch is EventWatch


class _RecordingSubscription:
    def __init__(self, inner: EventSubscription) -> None:
        self._inner = inner
        self.poll_calls = 0

    def poll(self) -> list[PeepEvent]:
        self.poll_calls += 1
        return self._inner.poll()


def test_run_is_single_poll_iteration(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        store.append_event(_make_event(event_id="e1"))
        store.append_event(_make_event(event_id="e2"))
        sub = _RecordingSubscription(EventSubscription(store))
        watch = EventWatch(sub)
        result = watch.run(lambda event: None)
        assert result == 2
        assert sub.poll_calls == 1
    finally:
        store.close()


def test_run_does_not_sleep(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import time

    sleeps: list[float] = []
    monkeypatch.setattr(time, "sleep", lambda seconds: sleeps.append(seconds))
    watch, store = _make_watch(tmp_path)
    try:
        store.append_event(_make_event(event_id="e1"))
        watch.run(lambda event: None)
        assert sleeps == []
    finally:
        store.close()
