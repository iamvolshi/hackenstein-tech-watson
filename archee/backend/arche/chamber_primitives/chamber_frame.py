"""Chamber frame primitive."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from ..attention import DetectedEvent, TriageDecision
from .lord_opinion import LordOpinion


@dataclass(slots=True)
class ChamberFrame:
    """The Chamber handoff frame.

    Carries detected events, triage disposition, and Lord opinions as positions
    for downstream Whisperers and Tribunal.
    """

    packet_id: str | None = None
    triage: TriageDecision | None = None
    events: list[DetectedEvent] = field(default_factory=list)
    opinions: list[LordOpinion] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        """Return a safe serializable Chamber frame."""
        return asdict(self)
