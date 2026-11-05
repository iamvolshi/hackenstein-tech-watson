from __future__ import annotations

from collections.abc import Callable

from peep.events import PeepEvent
from peep.subscription import EventSubscription

__all__ = ["EventWatch"]


class EventWatch:
    def __init__(
        self,
        subscription: EventSubscription,
    ) -> None:
        self._subscription = subscription

    def run(
        self,
        consumer: Callable[[PeepEvent], None],
    ) -> int:
        events = self._subscription.poll()
        for event in events:
            consumer(event)
        return len(events)
