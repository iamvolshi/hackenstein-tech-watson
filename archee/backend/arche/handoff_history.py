"""Handoff history.

Handoffs should be observable.
ARK should remember which workers received continuity and whether the handoff
appeared to preserve relationship coherence.
"""

from dataclasses import dataclass, field


@dataclass(slots=True)
class HandoffEvent:
    session_id: str
    from_worker_id: str | None
    to_worker_id: str
    continuity_version: str
    confidence: float
    timestamp: str
    notes: str = ""


@dataclass(slots=True)
class HandoffHistory:
    events: list[HandoffEvent] = field(default_factory=list)

    def record(self, event: HandoffEvent) -> None:
        self.events.append(event)

    def latest(self) -> HandoffEvent | None:
        if not self.events:
            return None

        return self.events[-1]

    @property
    def count(self) -> int:
        return len(self.events)
