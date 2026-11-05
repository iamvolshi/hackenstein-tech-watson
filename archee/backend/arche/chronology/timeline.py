from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .event import ChronologyEvent
from .event_chain import ChronologyEventChain


@dataclass(frozen=True, slots=True)
class TimelineEntry:
    """Read-only timeline rendering of a chronology event."""

    position: int
    event_id: str
    title: str
    summary: str
    occurred_at: str | None
    source: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_prompt_line(self) -> str:
        """Return compact read-only timeline line."""
        when = self.occurred_at or "unknown_time"
        return f"timeline:{self.position}|event:{self.event_id}|when:{when}|title:{self.title}|summary:{self.summary}"

    def to_dict(self) -> dict[str, Any]:
        """Return a plain dictionary representation."""
        return {
            "position": self.position,
            "event_id": self.event_id,
            "title": self.title,
            "summary": self.summary,
            "occurred_at": self.occurred_at,
            "source": self.source,
            "metadata": dict(self.metadata),
        }


def timeline_entry_from_event(*, position: int, event: ChronologyEvent) -> TimelineEntry:
    """Build a timeline entry from one chronology event."""
    return TimelineEntry(
        position=position,
        event_id=event.event_id,
        title=event.title,
        summary=event.summary,
        occurred_at=event.occurred_at,
        source=event.source,
        metadata={"tags": list(event.tags), "confidence": event.confidence},
    )


def build_timeline(chain: ChronologyEventChain) -> tuple[TimelineEntry, ...]:
    """Build timeline entries in existing event-chain order."""
    return tuple(
        timeline_entry_from_event(position=index + 1, event=event)
        for index, event in enumerate(chain.events)
    )


def timeline_as_prompt_lines(entries: tuple[TimelineEntry, ...] | list[TimelineEntry]) -> list[str]:
    """Return prompt lines for timeline entries."""
    return [entry.as_prompt_line() for entry in entries]
