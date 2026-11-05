from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class ChronologyEvent:
    """Inert record of something that happened."""

    event_id: str
    title: str
    summary: str
    source: str
    occurred_at: str | None = None
    confidence: float = 1.0
    tags: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_prompt_line(self) -> str:
        """Return a compact read-only line for downstream context."""
        when = self.occurred_at or "unknown_time"
        return f"event:{self.event_id}|when:{when}|title:{self.title}|summary:{self.summary}"

    def to_dict(self) -> dict[str, Any]:
        """Return a plain dictionary representation."""
        return {
            "event_id": self.event_id,
            "title": self.title,
            "summary": self.summary,
            "source": self.source,
            "occurred_at": self.occurred_at,
            "confidence": self.confidence,
            "tags": list(self.tags),
            "metadata": dict(self.metadata),
        }
