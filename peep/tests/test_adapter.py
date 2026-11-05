from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from peep.adapter import ExecutionAdapter
from peep.command import PeepCommand
from peep.events import SESSION_STARTED, PeepEvent
from peep.host import ExecutionHost
from peep.session import SESSION_STATE_CREATED, PeepSession
from peep.store import EventStore


class _FakeAdapter:
    def __init__(self) -> None:
        self._running = False
        self._events: list[PeepEvent] = []
        self.submitted: list[PeepCommand] = []

    def start(self) -> None:
        self._running = True

    def stop(self) -> None:
        self._running = False

    def is_running(self) -> bool:
        return self._running

    def submit(self, command: PeepCommand) -> None:
        self.submitted.append(command)

    def poll(self) -> list[PeepEvent]:
        events = list(self._events)
        self._events.clear()
        return events


def _running_adapter(_path: Path) -> tuple[ExecutionHost, _FakeAdapter, EventStore]:
    session = PeepSession(
        session_id="session-1",
        created_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        last_activity_at=datetime(2026, 8, 5, 12, 1, tzinfo=UTC),
        state=SESSION_STATE_CREATED,
    )
    store = EventStore(_path / "events.db")
    host = ExecutionHost(session, store)
    adapter = _FakeAdapter()
    host.attach(adapter)
    return host, adapter, store


def test_protocol_satisfied(tmp_path: Path) -> None:
    adapter: ExecutionAdapter = _FakeAdapter()
    adapter.start()
    assert adapter.is_running() is True
    adapter.stop()
    assert adapter.is_running() is False


def test_protocol_contains_submit() -> None:
    adapter: ExecutionAdapter = _FakeAdapter()
    command = PeepCommand(
        command_id="cmd-1",
        session_id="session-1",
        command_text="Get-Date",
        created_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        state="created",
    )
    adapter.submit(command)
    assert adapter.submitted == [command]


def test_running_state_changes(tmp_path: Path) -> None:
    _, adapter, _ = _running_adapter(tmp_path)
    assert adapter.is_running() is False
    adapter.start()
    assert adapter.is_running() is True
    adapter.stop()
    assert adapter.is_running() is False


def test_poll_returns_peep_event_list(tmp_path: Path) -> None:
    _, adapter, _ = _running_adapter(tmp_path)
    event = PeepEvent(
        event_id="evt-1",
        event_type=SESSION_STARTED,
        occurred_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
        source_type="test.source",
        source_id="source-1",
        session_id="session-1",
        sequence=0,
    )
    adapter._events.append(event)  # type: ignore[attr-defined]
    polled = adapter.poll()
    assert polled == [event]
    assert adapter.poll() == []


def test_host_accepts_canonical_adapter(tmp_path: Path) -> None:
    host = ExecutionHost(
        PeepSession(
            session_id="session-1",
            created_at=datetime(2026, 8, 5, 12, 0, tzinfo=UTC),
            last_activity_at=datetime(2026, 8, 5, 12, 1, tzinfo=UTC),
            state=SESSION_STATE_CREATED,
        ),
        EventStore(tmp_path / "events.db"),
    )
    adapter: ExecutionAdapter = _FakeAdapter()
    host.attach(adapter)


def test_host_detach_still_functions(tmp_path: Path) -> None:
    host, _, _ = _running_adapter(tmp_path)
    host.detach()
    host.attach(_FakeAdapter())
