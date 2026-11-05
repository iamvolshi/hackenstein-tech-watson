from __future__ import annotations

from collections.abc import Iterator

from peep.events import PeepEvent
from peep.store import EventStore

__all__ = ["EventReplay"]


class EventReplay:
    def __init__(self, store: EventStore) -> None:
        self._store = store

    def events(self) -> Iterator[PeepEvent]:
        yield from self._store.query_events()

    def session(self, session_id: str) -> Iterator[PeepEvent]:
        yield from self._store.query_events(session_id=session_id)

    def source(self, source_id: str) -> Iterator[PeepEvent]:
        yield from self._store.query_events(source_id=source_id)

    def event_type(self, event_type: str) -> Iterator[PeepEvent]:
        yield from self._store.query_events(event_type=event_type)

    def between(
        self,
        first_sequence: int,
        last_sequence: int,
    ) -> Iterator[PeepEvent]:
        if last_sequence < first_sequence:
            return
        yield from self._store.query_events(
            first_sequence=first_sequence,
            last_sequence=last_sequence,
        )
