from __future__ import annotations

from peep.adapter import ExecutionAdapter as ExecutionAdapter
from peep.command import PeepCommand, validate_command
from peep.events import PeepEvent, validate_event
from peep.session import PeepSession
from peep.store import EventStore

__all__ = ["ExecutionHost", "ExecutionAdapter"]


class ExecutionHost:
    def __init__(self, session: PeepSession, store: EventStore) -> None:
        self.session = session
        self.store = store
        self._adapter: ExecutionAdapter | None = None

    def attach(self, adapter: ExecutionAdapter) -> None:
        if self._adapter is not None:
            raise RuntimeError("execution adapter already attached")
        self._adapter = adapter

    def detach(self) -> None:
        self._adapter = None

    def publish(self, event: PeepEvent) -> None:
        validate_event(event)
        self.store.append_event(event)

    def submit(self, command: PeepCommand) -> None:
        validate_command(command)
        adapter = self._adapter
        if adapter is None:
            raise RuntimeError("no execution adapter attached")
        if not adapter.is_running():
            raise RuntimeError("execution adapter not running")
        adapter.submit(command)

    def poll(self) -> list[PeepEvent]:
        adapter = self._adapter
        if adapter is None:
            raise RuntimeError("no execution adapter attached")
        events = adapter.poll()
        for event in events:
            self.publish(event)
        return events
