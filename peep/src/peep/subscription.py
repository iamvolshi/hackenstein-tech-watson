from __future__ import annotations

from peep.events import PeepEvent
from peep.store import EventStore

__all__ = ["EventSubscription"]


class EventSubscription:
    def __init__(
        self,
        store: EventStore,
        initial_position: int = 0,
    ) -> None:
        if initial_position < 0:
            raise ValueError(
                "initial_position must be greater than or equal to 0"
            )
        stored_count = store.event_count()
        if initial_position > stored_count:
            raise ValueError("initial_position exceeds stored event count")
        self._store = store
        self._position = initial_position

    @property
    def position(self) -> int:
        return self._position

    def poll(self) -> list[PeepEvent]:
        count = self._store.event_count()
        if self._position > count:
            raise RuntimeError(
                "subscription position exceeds stored event count"
            )
        events = self._store.read_from_position(self._position)
        self._position += len(events)
        return events
