from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import peep
from peep.command import PeepCommand
from peep.events import SESSION_STARTED, PeepEvent
from peep.host import ExecutionAdapter, ExecutionHost
from peep.session import SESSION_STATE_CREATED, PeepSession
from peep.store import EventStore


class _FakeAdapter:
    def __init__(
        self,
        running: bool = False,
        poll_result: list[PeepEvent] | None = None,
    ) -> None:
        self.started = False
        self.stopped = False
        self._running = running
        self.submitted: list[PeepCommand] = []
        self.poll_result = poll_result if poll_result is not None else []
        self.poll_count = 0

    def start(self) -> None:
        self.started = True
        self._running = True

    def stop(self) -> None:
        self.stopped = True
        self._running = False

    def is_running(self) -> bool:
        return self._running

    def submit(self, command: PeepCommand) -> None:
        self.submitted.append(command)

    def poll(self) -> list[PeepEvent]:
        self.poll_count += 1
        return self.poll_result


def _make_session() -> PeepSession:
    return PeepSession(
        session_id="session-1",
        created_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        last_activity_at=datetime(2026, 8, 5, 12, 1, tzinfo=UTC),
        state=SESSION_STATE_CREATED,
    )


def _make_store(tmp_path: Path) -> EventStore:
    return EventStore(tmp_path / "events.db")


def _make_event() -> PeepEvent:
    return PeepEvent(
        event_id="evt-1",
        event_type=SESSION_STARTED,
        occurred_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        source_type="test.source",
        source_id="source-1",
        session_id="session-1",
        sequence=0,
    )


def test_host_accepts_first_adapter(tmp_path: Path) -> None:
    host = ExecutionHost(_make_session(), _make_store(tmp_path))
    adapter: ExecutionAdapter = _FakeAdapter()
    host.attach(adapter)
    assert adapter is not None


def test_second_adapter_raises(tmp_path: Path) -> None:
    host = ExecutionHost(_make_session(), _make_store(tmp_path))
    host.attach(_FakeAdapter())
    try:
        host.attach(_FakeAdapter())
    except RuntimeError as exc:
        assert str(exc) == "execution adapter already attached"
    else:
        raise AssertionError("expected RuntimeError")


def test_detach_removes_adapter(tmp_path: Path) -> None:
    host = ExecutionHost(_make_session(), _make_store(tmp_path))
    host.attach(_FakeAdapter())
    host.detach()
    host.attach(_FakeAdapter())


def test_detach_without_adapter_succeeds(tmp_path: Path) -> None:
    host = ExecutionHost(_make_session(), _make_store(tmp_path))
    host.detach()
    host.attach(_FakeAdapter())


def test_publish_persists_event(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    host = ExecutionHost(_make_session(), store)
    event = _make_event()
    host.publish(event)
    assert store.get_event("evt-1") == event


def test_publish_preserves_event_unchanged(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    host = ExecutionHost(_make_session(), store)
    event = _make_event()
    before = event
    host.publish(event)
    assert event is before


def test_publish_validates_events(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    host = ExecutionHost(_make_session(), store)
    invalid = _make_event()
    object.__setattr__(invalid, "event_id", "")
    import pytest

    with pytest.raises(ValueError):
        host.publish(invalid)


def test_host_stores_supplied_session(tmp_path: Path) -> None:
    session = _make_session()
    host = ExecutionHost(session, _make_store(tmp_path))
    assert host.session is session


def test_host_stores_supplied_store(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    host = ExecutionHost(_make_session(), store)
    assert host.store is store


def test_package_exports_reference_canonical_objects() -> None:
    assert peep.ExecutionHost is ExecutionHost
    assert peep.ExecutionAdapter is ExecutionAdapter


def _make_command() -> PeepCommand:
    return PeepCommand(
        command_id="cmd-1",
        session_id="session-1",
        command_text="Get-Date",
        created_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        state="created",
    )


def test_host_submit_rejects_missing_adapter(tmp_path: Path) -> None:
    host = ExecutionHost(_make_session(), _make_store(tmp_path))
    try:
        host.submit(_make_command())
    except RuntimeError as exc:
        assert str(exc) == "no execution adapter attached"
    else:
        raise AssertionError("expected RuntimeError")


def test_host_submit_rejects_stopped_adapter(tmp_path: Path) -> None:
    host = ExecutionHost(_make_session(), _make_store(tmp_path))
    host.attach(_FakeAdapter(running=False))
    try:
        host.submit(_make_command())
    except RuntimeError as exc:
        assert str(exc) == "execution adapter not running"
    else:
        raise AssertionError("expected RuntimeError")


def test_host_submit_forwards_command_unchanged(tmp_path: Path) -> None:
    host = ExecutionHost(_make_session(), _make_store(tmp_path))
    adapter = _FakeAdapter(running=True)
    host.attach(adapter)
    command = _make_command()
    host.submit(command)
    assert adapter.submitted == [command]


def _make_event_with_id(event_id: str) -> PeepEvent:
    return PeepEvent(
        event_id=event_id,
        event_type=SESSION_STARTED,
        occurred_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        source_type="test.source",
        source_id="source-1",
        session_id="session-1",
        sequence=0,
    )


def test_host_poll_rejects_missing_adapter(tmp_path: Path) -> None:
    host = ExecutionHost(_make_session(), _make_store(tmp_path))
    try:
        host.poll()
    except RuntimeError as exc:
        assert str(exc) == "no execution adapter attached"
    else:
        raise AssertionError("expected RuntimeError")


def test_host_poll_calls_stopped_adapter(tmp_path: Path) -> None:
    host = ExecutionHost(_make_session(), _make_store(tmp_path))
    adapter = _FakeAdapter(running=False, poll_result=[_make_event_with_id("e1")])
    host.attach(adapter)
    returned = host.poll()
    assert adapter.poll_count == 1
    assert returned == [_make_event_with_id("e1")]


def test_host_poll_returns_stopped_adapter_list_object(tmp_path: Path) -> None:
    host = ExecutionHost(_make_session(), _make_store(tmp_path))
    result = [_make_event_with_id("e1")]
    adapter = _FakeAdapter(running=False, poll_result=result)
    host.attach(adapter)
    returned = host.poll()
    assert returned is result


def test_host_poll_persists_exit_event_from_stopped_adapter(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    host = ExecutionHost(_make_session(), store)
    exit_event = _make_event_with_id("exit-1")
    adapter = _FakeAdapter(running=False, poll_result=[exit_event])
    host.attach(adapter)
    host.poll()
    assert store.get_event("exit-1") == exit_event


def test_host_poll_empty_when_stopped_adapter_empty(tmp_path: Path) -> None:
    host = ExecutionHost(_make_session(), _make_store(tmp_path))
    result: list[PeepEvent] = []
    adapter = _FakeAdapter(running=False, poll_result=result)
    host.attach(adapter)
    returned = host.poll()
    assert returned == []
    assert returned is result


def test_host_submit_rejects_stopped_adapter_preserved(tmp_path: Path) -> None:
    host = ExecutionHost(_make_session(), _make_store(tmp_path))
    host.attach(_FakeAdapter(running=False))
    try:
        host.submit(_make_command())
    except RuntimeError as exc:
        assert str(exc) == "execution adapter not running"
    else:
        raise AssertionError("expected RuntimeError")


def test_host_poll_calls_adapter_exactly_once(tmp_path: Path) -> None:
    host = ExecutionHost(_make_session(), _make_store(tmp_path))
    adapter = _FakeAdapter(running=True, poll_result=[_make_event_with_id("e1")])
    host.attach(adapter)
    host.poll()
    assert adapter.poll_count == 1


def test_host_poll_returns_same_list_object(tmp_path: Path) -> None:
    host = ExecutionHost(_make_session(), _make_store(tmp_path))
    result = [_make_event_with_id("e1")]
    adapter = _FakeAdapter(running=True, poll_result=result)
    host.attach(adapter)
    returned = host.poll()
    assert returned is result


def test_host_poll_persists_one_event(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    host = ExecutionHost(_make_session(), store)
    adapter = _FakeAdapter(running=True, poll_result=[_make_event_with_id("e1")])
    host.attach(adapter)
    host.poll()
    assert store.get_event("e1") is not None


def test_host_poll_persists_multiple_in_order(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    host = ExecutionHost(_make_session(), store)
    event_a = _make_event_with_id("e1")
    event_b = _make_event_with_id("e2")
    adapter = _FakeAdapter(running=True, poll_result=[event_a, event_b])
    host.attach(adapter)
    host.poll()
    assert store.get_event("e1") == event_a
    assert store.get_event("e2") == event_b


def test_host_poll_persisted_events_unchanged(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    host = ExecutionHost(_make_session(), store)
    event = _make_event_with_id("e1")
    adapter = _FakeAdapter(running=True, poll_result=[event])
    host.attach(adapter)
    host.poll()
    fetched = store.get_event("e1")
    assert fetched == event


def test_host_poll_returns_empty_list_when_adapter_empty(tmp_path: Path) -> None:
    host = ExecutionHost(_make_session(), _make_store(tmp_path))
    result: list[PeepEvent] = []
    adapter = _FakeAdapter(running=True, poll_result=result)
    host.attach(adapter)
    returned = host.poll()
    assert returned == []
    assert returned is result


def test_host_poll_propagates_invalid_event(tmp_path: Path) -> None:
    host = ExecutionHost(_make_session(), _make_store(tmp_path))
    invalid = _make_event_with_id("")
    adapter = _FakeAdapter(running=True, poll_result=[invalid])
    host.attach(adapter)
    import pytest

    with pytest.raises(ValueError):
        host.poll()


def test_host_poll_publication_failure_stops_later_events(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    host = ExecutionHost(_make_session(), store)
    valid = _make_event_with_id("e1")
    invalid = _make_event_with_id("")
    adapter = _FakeAdapter(running=True, poll_result=[valid, invalid])
    host.attach(adapter)
    import pytest

    with pytest.raises(ValueError):
        host.poll()
    assert store.get_event("e1") is not None
    assert store.get_event("") is None
