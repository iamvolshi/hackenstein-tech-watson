from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .event import ChronologyEvent


@dataclass(frozen=True, slots=True)
class ChronologyEventChain:
    """Ordered chain of chronology events."""

    chain_id: str
    events: tuple[ChronologyEvent, ...]
    source: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.chain_id:
            raise ValueError("chain_id is required")
        if not self.source:
            raise ValueError("source is required")
        if not self.events:
            raise ValueError("events are required")

    def event_ids(self) -> list[str]:
        """Return event ids in chain order."""
        return [event.event_id for event in self.events]

    def as_prompt_lines(self) -> list[str]:
        """Return compact read-only event lines in chain order."""
        return [event.as_prompt_line() for event in self.events]

    def to_dict(self) -> dict[str, Any]:
        """Return a plain dictionary representation."""
        return {
            "chain_id": self.chain_id,
            "event_ids": self.event_ids(),
            "events": [event.to_dict() for event in self.events],
            "source": self.source,
            "metadata": dict(self.metadata),
        }
