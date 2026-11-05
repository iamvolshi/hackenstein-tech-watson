"""Triage decision primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class TriageDecision:
    """Attention routing decision for detected events.

    Triage determines whether cognition should be spent at all.
    """

    packet_id: str | None = None
    disposition: str = "background"
    attention_level: int = 0
    queue: str | None = None
    reason: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable triage decision."""
        return asdict(self)
