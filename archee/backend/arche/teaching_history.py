"""Teaching history.

Teaching should be observable.
ARK should remember when workers were taught and why.
"""

from dataclasses import dataclass, field


@dataclass(slots=True)
class TeachingEvent:
    worker_id: str
    cartridge_version: str
    reason: str
    confidence: float
    timestamp: str


@dataclass(slots=True)
class TeachingHistory:
    events: list[TeachingEvent] = field(default_factory=list)

    def record(self, event: TeachingEvent) -> None:
        self.events.append(event)

    @property
    def count(self) -> int:
        return len(self.events)
